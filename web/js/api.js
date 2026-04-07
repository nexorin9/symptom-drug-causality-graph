/**
 * API 客户端封装
 * 封装与后端 FastAPI 服务的所有通信
 */

const API_BASE_URL = 'http://localhost:8000';

const API = {
    /**
     * 执行 API 请求
     */
    async request(endpoint, options = {}) {
        const url = `${API_BASE_URL}${endpoint}`;
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
            },
        };

        const config = { ...defaultOptions, ...options };

        try {
            const response = await fetch(url, config);

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `HTTP ${response.status}`);
            }

            return await response.json();
        } catch (error) {
            if (error.name === 'TypeError' && error.message.includes('fetch')) {
                throw new Error('无法连接到API服务器，请确保后端服务已启动');
            }
            throw error;
        }
    },

    /**
     * 健康检查
     */
    async healthCheck() {
        return this.request('/health');
    },

    /**
     * 从病历文本抽取 SVO 三元组
     * @param {string} text - 病历文本
     * @param {string} department - 科室名称
     * @param {string} recordId - 病历ID（可选）
     */
    async extract(text, department, recordId = null) {
        return this.request('/extract', {
            method: 'POST',
            body: JSON.stringify({
                text,
                department,
                record_id: recordId,
            }),
        });
    },

    /**
     * 构建或更新因果图谱
     * @param {string} medicalRecordsPath - 病历JSON文件路径
     * @param {string} department - 科室筛选（可选）
     * @param {boolean} reset - 是否重置现有图谱
     */
    async buildGraph(medicalRecordsPath, department = null, reset = true) {
        return this.request('/graph/build', {
            method: 'POST',
            body: JSON.stringify({
                medical_records_path: medicalRecordsPath,
                department,
                reset,
            }),
        });
    },

    /**
     * 获取图谱统计信息
     */
    async getGraphStats() {
        return this.request('/graph/stats');
    },

    /**
     * 运行超适应症用药检测
     * @param {number} topN - 返回前N个信号
     * @param {number} minFrequency - 最小频次阈值
     * @param {number} minAnomalyScore - 最小异常分数阈值
     * @param {string} department - 科室筛选（可选）
     */
    async detectOffLabel(topN = 20, minFrequency = 1, minAnomalyScore = 0, department = null) {
        return this.request('/detect/off-label', {
            method: 'POST',
            body: JSON.stringify({
                top_n: topN,
                min_frequency: minFrequency,
                min_anomaly_score: minAnomalyScore,
                department,
            }),
        });
    },

    /**
     * 获取超适应症信号列表
     * @param {number} topN - 返回前N个信号
     * @param {string} department - 科室筛选（可选）
     * @param {Array} departments - 多科室筛选（可选）
     * @param {string} startDate - 开始日期筛选（可选，格式YYYY-MM-DD）
     * @param {string} endDate - 结束日期筛选（可选，格式YYYY-MM-DD）
     */
    async getSignals(topN = 50, department = null, departments = null, startDate = null, endDate = null) {
        const params = new URLSearchParams({ top_n: topN });
        if (department) {
            params.append('department', department);
        }
        if (departments && departments.length > 0) {
            departments.forEach(d => params.append('departments', d));
        }
        if (startDate) {
            params.append('start_date', startDate);
        }
        if (endDate) {
            params.append('end_date', endDate);
        }
        return this.request(`/signals?${params.toString()}`);
    },

    /**
     * 轮询获取最新信号（用于自动刷新）
     * @param {number} topN - 返回前N个信号
     * @param {number} intervalMs - 轮询间隔（毫秒）
     * @param {Function} onUpdate - 数据更新回调
     * @param {number} maxIterations - 最大轮询次数（0=无限）
     * @returns {Function} 停止轮询的函数
     */
    pollSignals(topN = 50, intervalMs = 30000, onUpdate = null, maxIterations = 0) {
        let iteration = 0;
        let stopped = false;

        const stop = () => { stopped = true; };

        const poll = async () => {
            if (stopped) return;

            try {
                const data = await this.getSignals(topN);
                if (onUpdate && !stopped) {
                    onUpdate(data);
                }
            } catch (error) {
                console.error('Polling error:', error);
            }

            iteration++;
            if (!stopped && (maxIterations === 0 || iteration < maxIterations)) {
                setTimeout(poll, intervalMs);
            }
        };

        // 立即执行一次
        poll();
        return stop;
    },

    /**
     * 导出图谱为字典格式
     */
    async exportGraph() {
        return this.request('/graph/export');
    },

    /**
     * 获取节点度数统计
     * 返回哪些药物连接最多症状
     */
    async getDegreeStats() {
        return this.request('/graph/degree');
    },

    /**
     * 获取社区检测结果（Louvain算法）
     * @param {number} resolution - 分辨率参数（越大社区越小越多）
     */
    async getCommunities(resolution = 1.0) {
        return this.request(`/graph/communities?resolution=${resolution}`);
    },

    /**
     * 获取历史信号趋势
     */
    async getSignalsHistory() {
        return this.request('/signals/history');
    },
};

// 导出为全局变量
window.API = API;
