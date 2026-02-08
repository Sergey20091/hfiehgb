/**
 * 🔥 ПРОДВИНУТЫЙ WEBSOCKET КЛИЕНТ
 * Бинарный протокол, компрессия, очереди, оптимистичные обновления, метрики
 */

class WebSocketClient {
    constructor(url, options = {}) {
        this.url = url;
        this.options = {
            reconnect: true,
            maxReconnectAttempts: Infinity,
            reconnectDelay: 1000,
            reconnectDelayMax: 30000,
            heartbeatInterval: 30000,
            batchTimeout: 100,
            maxBatchSize: 10,
            compression: true,
            ...options
        };
        
        this.ws = null;
        this.connId = null;
        this.userId = null;
        this.reconnectAttempts = 0;
        this.reconnectTimer = null;
        this.heartbeatTimer = null;
        this.messageQueue = [];
        this.batchBuffer = [];
        this.pendingRequests = new Map(); // ID запроса -> Promise resolver
        this.isConnected = false;
        this.metrics = {
            messagesSent: 0,
            messagesReceived: 0,
            bytesSent: 0,
            bytesReceived: 0,
            avgLatency: 0,
            errors: 0
        };
        this.latencies = [];
        
        // Callbacks
        this.onConnect = null;
        this.onDisconnect = null;
        this.onError = null;
        this.onMessage = null;
        
        // Batch обработчик
        this.batchTimer = null;
    }
    
    connect(userId = null) {
        return new Promise((resolve, reject) => {
            try {
                const url = userId ? `${this.url}?user_id=${userId}` : this.url;
                this.userId = userId;
                this.ws = new WebSocket(url);
                
                this.ws.binaryType = 'arraybuffer';
                
                this.ws.onopen = () => {
                    console.log('✅ WebSocket подключен');
                    this.isConnected = true;
                    this.reconnectAttempts = 0;
                    
                    // Запускаем heartbeat
                    this._startHeartbeat();
                    
                    // Запускаем батч обработчик
                    this._startBatchProcessor();
                    
                    // Отправляем очередь сообщений
                    this._flushMessageQueue();
                    
                    if (this.onConnect) this.onConnect();
                    resolve();
                };
                
                this.ws.onmessage = (event) => {
                    this._handleMessage(event);
                };
                
                this.ws.onerror = (error) => {
                    console.error('❌ WebSocket ошибка:', error);
                    this.metrics.errors++;
                    if (this.onError) this.onError(error);
                    reject(error);
                };
                
                this.ws.onclose = () => {
                    console.log('WebSocket отключен');
                    this.isConnected = false;
                    this._stopHeartbeat();
                    this._stopBatchProcessor();
                    
                    if (this.onDisconnect) this.onDisconnect();
                    
                    // Автоматическое переподключение
                    if (this.options.reconnect) {
                        this._reconnect();
                    }
                };
            } catch (e) {
                reject(e);
            }
        });
    }
    
    disconnect() {
        this.options.reconnect = false;
        if (this.ws) {
            this.ws.close();
        }
        this._stopHeartbeat();
        this._stopBatchProcessor();
    }
    
    // ==================== ОТПРАВКА СООБЩЕНИЙ ====================
    
    async send(messageType, payload = {}, priority = 0) {
        return new Promise((resolve, reject) => {
            const messageId = this._generateId();
            const message = {
                id: messageId,
                type: messageType,
                payload: payload,
                ts: Date.now() / 1000,
                priority: priority
            };
            
            // Сохраняем Promise resolver для ответа
            this.pendingRequests.set(messageId, { resolve, reject, timestamp: Date.now() });
            
            // Добавляем в очередь
            if (!this.isConnected) {
                this.messageQueue.push(message);
                // В офлайн режиме используем оптимистичное обновление
                if (this.options.optimistic) {
                    resolve({ optimistic: true });
                }
            } else {
                this._sendMessage(message);
            }
            
            // Таймаут для запроса
            setTimeout(() => {
                if (this.pendingRequests.has(messageId)) {
                    this.pendingRequests.delete(messageId);
                    reject(new Error('Request timeout'));
                }
            }, 30000); // 30 секунд
        });
    }
    
    _sendMessage(message) {
        if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
            this.messageQueue.push(message);
            return;
        }
        
        try {
            // Сериализация
            const jsonStr = JSON.stringify(message);
            const dataBytes = new TextEncoder().encode(jsonStr);
            
            // Компрессия для больших сообщений
            let finalBytes;
            if (this.options.compression && dataBytes.length > 1024) {
                // Используем CompressionStream (современный API) или pako
                finalBytes = dataBytes; // Упрощенно, можно добавить pako
            } else {
                finalBytes = dataBytes;
            }
            
            // Отправка
            this.ws.send(finalBytes);
            
            // Метрики
            this.metrics.messagesSent++;
            this.metrics.bytesSent += finalBytes.byteLength;
        } catch (e) {
            console.error('Ошибка отправки сообщения:', e);
            this.metrics.errors++;
            this.messageQueue.push(message);
        }
    }
    
    // Батч отправка
    _startBatchProcessor() {
        if (this.batchTimer) return;
        
        this.batchTimer = setInterval(() => {
            if (this.batchBuffer.length > 0) {
                const batch = this.batchBuffer.splice(0, this.options.maxBatchSize);
                if (batch.length > 0) {
                    this.send(9, { requests: batch }, 5); // MessageType.REQ_BATCH
                }
            }
        }, this.options.batchTimeout);
    }
    
    _stopBatchProcessor() {
        if (this.batchTimer) {
            clearInterval(this.batchTimer);
            this.batchTimer = null;
        }
    }
    
    // ==================== ОБРАБОТКА СООБЩЕНИЙ ====================
    
    _handleMessage(event) {
        try {
            // Декодирование
            let dataBytes;
            if (event.data instanceof ArrayBuffer) {
                dataBytes = new Uint8Array(event.data);
            } else if (event.data instanceof Blob) {
                // Читаем Blob
                const reader = new FileReader();
                reader.onload = () => {
                    this._processMessage(reader.result);
                };
                reader.readAsArrayBuffer(event.data);
                return;
            } else {
                dataBytes = new TextEncoder().encode(event.data);
            }
            
            // Декомпрессия (если нужно)
            let jsonStr;
            try {
                // Попытка декомпрессии
                // const decompressed = pako.inflate(dataBytes); // если используется pako
                // jsonStr = new TextDecoder().decode(decompressed);
                jsonStr = new TextDecoder().decode(dataBytes);
            } catch (e) {
                jsonStr = new TextDecoder().decode(dataBytes);
            }
            
            // Парсинг JSON
            const data = JSON.parse(jsonStr);
            
            // Метрики
            this.metrics.messagesReceived++;
            this.metrics.bytesReceived += dataBytes.byteLength;
            
            // Обработка
            this._processMessage(data);
        } catch (e) {
            console.error('Ошибка обработки сообщения:', e);
            this.metrics.errors++;
        }
    }
    
    _processMessage(data) {
        // Обработка батч ответов
        if (data.type === 109) { // RESP_BATCH
            const responses = data.payload.responses || [];
            responses.forEach(resp => this._processMessage(resp));
            return;
        }
        
        // Ответ на запрос
        if (data.id && this.pendingRequests.has(data.id)) {
            const { resolve, reject, timestamp } = this.pendingRequests.get(data.id);
            this.pendingRequests.delete(data.id);
            
            // Вычисляем латентность
            const latency = Date.now() - timestamp;
            this.latencies.push(latency);
            if (this.latencies.length > 100) {
                this.latencies.shift();
            }
            this.metrics.avgLatency = this.latencies.reduce((a, b) => a + b, 0) / this.latencies.length;
            
            if (data.type === 199) { // RESP_ERROR
                reject(new Error(data.payload.error || 'Unknown error'));
            } else {
                resolve(data);
            }
            return;
        }
        
        // Уведомления
        if (data.type >= 200) {
            this._handleNotification(data);
            if (this.onMessage) this.onMessage(data);
        }
    }
    
    _handleNotification(data) {
        switch (data.type) {
            case 201: // NOTIFY_USER_SWITCHED
                console.log('Пользователь переключен');
                if (window.loadUsers) window.loadUsers();
                break;
            case 202: // NOTIFY_USER_ADDED
                console.log('Пользователь добавлен');
                if (window.loadUsers) window.loadUsers();
                break;
            case 203: // NOTIFY_DATA_UPDATED
                console.log('Данные обновлены:', data.payload);
                if (data.payload.section && window.refreshSection) {
                    window.refreshSection(data.payload.section);
                }
                break;
            case 204: // NOTIFY_CACHE_INVALIDATED
                console.log('Кэш инвалидирован');
                break;
        }
    }
    
    // ==================== ВСПОМОГАТЕЛЬНЫЕ ====================
    
    _startHeartbeat() {
        this._stopHeartbeat();
        this.heartbeatTimer = setInterval(() => {
            if (this.isConnected) {
                this.send(8, {}, 10); // MessageType.REQ_PING
            }
        }, this.options.heartbeatInterval);
    }
    
    _stopHeartbeat() {
        if (this.heartbeatTimer) {
            clearInterval(this.heartbeatTimer);
            this.heartbeatTimer = null;
        }
    }
    
    _reconnect() {
        if (this.reconnectAttempts >= this.options.maxReconnectAttempts) {
            console.error('Достигнуто максимальное количество попыток переподключения');
            return;
        }
        
        this.reconnectAttempts++;
        const delay = Math.min(
            this.options.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1),
            this.options.reconnectDelayMax
        );
        
        console.log(`Переподключение через ${delay}ms... (попытка ${this.reconnectAttempts})`);
        
        this.reconnectTimer = setTimeout(() => {
            this.connect(this.userId).catch(console.error);
        }, delay);
    }
    
    _flushMessageQueue() {
        while (this.messageQueue.length > 0 && this.isConnected) {
            const message = this.messageQueue.shift();
            this._sendMessage(message);
        }
    }
    
    _generateId() {
        return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    }
    
    // ==================== API МЕТОДЫ ====================
    
    async getUsers() {
        const response = await this.send(1); // REQ_USERS
        return response.payload;
    }
    
    async addUser(name, sessionid, cookies) {
        const response = await this.send(2, { name, sessionid, cookies }); // REQ_ADD_USER
        return response.payload;
    }
    
    async switchUser(userId) {
        const response = await this.send(3, { user_id: userId }); // REQ_SWITCH_USER
        return response.payload;
    }
    
    async getMarks(date) {
        const response = await this.send(4, { date }); // REQ_MARKS
        return response.payload;
    }
    
    async getHomework(date = null, activeWeek = false) {
        const response = await this.send(5, { date, active_week: activeWeek }); // REQ_HOMEWORK
        return response.payload;
    }
    
    async getJournal(date) {
        const response = await this.send(6, { date }); // REQ_JOURNAL
        return response.payload;
    }
    
    async getStatistics(date) {
        const response = await this.send(7, { date }); // REQ_STATISTICS
        return response.payload;
    }
    
    getMetrics() {
        return {
            ...this.metrics,
            isConnected: this.isConnected,
            reconnectAttempts: this.reconnectAttempts
        };
    }
}

// Глобальный экземпляр
let wsClient = null;

function initWebSocketClient(userId = null) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    wsClient = new WebSocketClient(wsUrl, {
        reconnect: true,
        heartbeatInterval: 30000,
        batchTimeout: 100,
        compression: true,
        optimistic: true // Оптимистичные обновления
    });
    
    wsClient.onConnect = () => {
        console.log('✅ WebSocket клиент подключен');
        if (window.showNotification) {
            window.showNotification('Соединение установлено', 'success');
        }
    };
    
    wsClient.onDisconnect = () => {
        console.log('❌ WebSocket клиент отключен');
        if (window.showNotification) {
            window.showNotification('Соединение потеряно. Переподключение...', 'warning');
        }
    };
    
    wsClient.onError = (error) => {
        console.error('WebSocket ошибка:', error);
        if (window.showNotification) {
            window.showNotification('Ошибка соединения', 'error');
        }
    };
    
    // Подключение
    wsClient.connect(userId).catch(console.error);
    
    return wsClient;
}

// Экспорт
if (typeof window !== 'undefined') {
    window.WebSocketClient = WebSocketClient;
    window.initWebSocketClient = initWebSocketClient;
    window.wsClient = null; // Будет инициализирован при загрузке
}


