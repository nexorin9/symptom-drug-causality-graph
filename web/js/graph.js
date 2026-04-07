/**
 * D3.js 力导向图谱渲染器
 * 用于可视化症状-药物因果关系图谱
 */

// 社区颜色映射表
const COMMUNITY_COLORS = [
    '#e74c3c', '#3498db', '#2ecc71', '#f39c12', '#9b59b6',
    '#1abc9c', '#e67e22', '#34495e', '#16a085', '#c0392b',
    '#27ae60', '#2980b9', '#8e44ad', '#d35400', '#2c3e50'
];

const GraphRenderer = {
    svg: null,
    simulation: null,
    zoom: null,
    g: null,
    width: 0,
    height: 0,
    communityData: null,

    /**
     * 渲染图谱
     * @param {Object} data - 图谱数据 {nodes: [], edges: []}
     * @param {Object} options - 渲染选项
     */
    render(data, options = {}) {
        const {
            edgeWeightScale = 2,
            nodeSizeScale = 2,
            signals = [],
            communities = null,
            showCommunities = false
        } = options;

        // 保存社区数据
        this.communityData = communities;
        this.showCommunities = showCommunities;

        // 清理旧渲染
        this.clear();

        // 获取容器尺寸
        const container = document.getElementById('graph-container');
        this.width = container.clientWidth;
        this.height = container.clientHeight;

        // 创建 SVG
        this.svg = d3.select('#graph-svg')
            .attr('width', this.width)
            .attr('height', this.height);

        // 创建缩放行为
        this.zoom = d3.zoom()
            .scaleExtent([0.1, 4])
            .on('zoom', (event) => {
                this.g.attr('transform', event.transform);
            });

        this.svg.call(this.zoom);

        // 创建主容器
        this.g = this.svg.append('g');

        // 构建信号集合用于标记超适应症边
        const offLabelPairs = new Set();
        signals.forEach(s => {
            if (!s.is_indicated) {
                offLabelPairs.add(`${s.drug_name}-${s.symptom}`);
            }
        });

        // 构建社区节点映射
        const nodeToCommunity = {};
        if (communities && communities.node_to_community) {
            Object.assign(nodeToCommunity, communities.node_to_community);
        }

        // 预处理数据
        const nodes = data.nodes.map(n => ({
            ...n,
            community: nodeToCommunity[n.id] ?? -1
        }));

        const edges = data.edges.map(e => ({
            ...e,
            isOffLabel: offLabelPairs.has(`${e.drug}-${e.symptom}`) ||
                        offLabelPairs.has(`${this.findNodeName(data.nodes, e.source)}-${this.findNodeName(data.nodes, e.target)}`)
        }));

        // 创建力模拟
        this.simulation = d3.forceSimulation(nodes)
            .force('link', d3.forceLink(edges)
                .id(d => d.id)
                .distance(100)
                .strength(0.5))
            .force('charge', d3.forceManyBody()
                .strength(-300))
            .force('center', d3.forceCenter(this.width / 2, this.height / 2))
            .force('collision', d3.forceCollide()
                .radius(d => this.getNodeRadius(d) * nodeSizeScale + 10));

        // 绘制边
        const links = this.g.append('g')
            .attr('class', 'links')
            .selectAll('line')
            .data(edges)
            .enter()
            .append('line')
            .attr('class', d => `link ${d.isOffLabel ? 'off-label' : 'normal'}`)
            .attr('stroke-width', d => Math.sqrt(d.weight || 1) * edgeWeightScale);

        // 绘制节点组
        const nodeGroups = this.g.append('g')
            .attr('class', 'nodes')
            .selectAll('g')
            .data(nodes)
            .enter()
            .append('g')
            .attr('class', 'node')
            .call(d3.drag()
                .on('start', (event, d) => this.dragStarted(event, d))
                .on('drag', (event, d) => this.dragged(event, d))
                .on('end', (event, d) => this.dragEnded(event, d)));

        // 根据节点类型绘制不同形状，并支持社区着色
        nodeGroups.each(function(d) {
            const group = d3.select(this);

            // 确定节点颜色
            let nodeColor;
            if (showCommunities && d.community >= 0) {
                nodeColor = COMMUNITY_COLORS[d.community % COMMUNITY_COLORS.length];
            } else if (d.node_type === 'drug') {
                nodeColor = '#3498db';
            } else {
                nodeColor = '#27ae60';
            }

            if (d.node_type === 'drug') {
                // 药物节点：方块
                group.append('rect')
                    .attr('width', 24 * nodeSizeScale)
                    .attr('height', 24 * nodeSizeScale)
                    .attr('x', -12 * nodeSizeScale)
                    .attr('y', -12 * nodeSizeScale)
                    .attr('rx', 4)
                    .attr('fill', nodeColor)
                    .attr('class', 'drug-node');
            } else {
                // 症状节点：圆
                group.append('circle')
                    .attr('r', 12 * nodeSizeScale)
                    .attr('fill', nodeColor)
                    .attr('class', 'symptom-node');
            }
        });

        // 添加节点标签
        nodeGroups.append('text')
            .attr('dy', d => d.node_type === 'drug' ? 24 * nodeSizeScale + 14 : 12 * nodeSizeScale + 14)
            .attr('class', d => d.node_type === 'drug' ? 'drug-label' : 'symptom-label')
            .text(d => d.id);

        // 添加交互
        nodeGroups
            .on('click', (event, d) => this.onNodeClick(event, d, data))
            .on('mouseover', (event, d) => this.onNodeMouseOver(event, d))
            .on('mouseout', () => this.onNodeMouseOut());

        // 模拟更新
        this.simulation.on('tick', () => {
            links
                .attr('x1', d => d.source.x)
                .attr('y1', d => d.source.y)
                .attr('x2', d => d.target.x)
                .attr('y2', d => d.target.y);

            nodeGroups.attr('transform', d => `translate(${d.x},${d.y})`);
        });

        // 初始缩放适应
        this.resetZoom();
    },

    /**
     * 获取节点半径
     */
    getNodeRadius(d) {
        if (d.node_type === 'drug') {
            return 12;
        }
        return 10;
    },

    /**
     * 查找节点名称
     */
    findNodeName(nodes, nodeId) {
        const node = nodes.find(n => n.id === nodeId);
        return node ? node.id : nodeId;
    },

    /**
     * 拖拽开始
     */
    dragStarted(event, d) {
        if (!event.active) this.simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
    },

    /**
     * 拖拽中
     */
    dragged(event, d) {
        d.fx = event.x;
        d.fy = event.y;
    },

    /**
     * 拖拽结束
     */
    dragEnded(event, d) {
        if (!event.active) this.simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
    },

    /**
     * 节点点击事件
     */
    onNodeClick(event, d, graphData) {
        event.stopPropagation();

        const detailContent = document.getElementById('detail-content');

        // 构建节点详情
        let html = `<div class="node-detail">`;
        html += `<h3>${d.node_type === 'drug' ? '💊' : '🤒'} ${d.id}</h3>`;

        if (d.node_type === 'drug') {
            // 药物节点详情
            html += `<div class="detail-row"><span class="detail-label">节点类型</span><span class="detail-value">药物</span></div>`;
            html += `<div class="detail-row"><span class="detail-label">科室</span><span class="detail-value">${d.department || '未知'}</span></div>`;

            // 查找连接的节点
            const connectedSymptoms = graphData.edges
                .filter(e => e.source === d.id || e.target === d.id)
                .map(e => e.source === d.id ? e.target : e.source);

            html += `<div class="detail-row"><span class="detail-label">关联症状</span><span class="detail-value">${connectedSymptoms.length}个</span></div>`;
            html += `<div class="detail-row"><span class="detail-label">症状列表</span><span class="detail-value">${connectedSymptoms.slice(0, 5).join(', ')}${connectedSymptoms.length > 5 ? '...' : ''}</span></div>`;

            // 查找度数
            const degree = graphData.edges.filter(e => e.source === d.id || e.target === d.id).length;
            html += `<div class="detail-row"><span class="detail-label">度数</span><span class="detail-value">${degree}</span></div>`;

            // 显示社区信息
            if (this.showCommunities && d.community !== undefined && d.community >= 0) {
                const communityColor = COMMUNITY_COLORS[d.community % COMMUNITY_COLORS.length];
                html += `<div class="detail-row"><span class="detail-label">所属集群</span><span class="detail-value"><span style="display:inline-block;width:12px;height:12px;background:${communityColor};border-radius:2px;margin-right:4px;vertical-align:middle;"></span>集群${d.community}</span></div>`;
            }
        } else {
            // 症状节点详情
            html += `<div class="detail-row"><span class="detail-label">节点类型</span><span class="detail-value">症状</span></div>`;
            html += `<div class="detail-row"><span class="detail-label">科室</span><span class="detail-value">${d.department || '未知'}</span></div>`;

            // 查找连接的药物
            const connectedDrugs = graphData.edges
                .filter(e => e.source === d.id || e.target === d.id)
                .map(e => e.source === d.id ? e.target : e.source);

            html += `<div class="detail-row"><span class="detail-label">关联药物</span><span class="detail-value">${connectedDrugs.length}种</span></div>`;
            html += `<div class="detail-row"><span class="detail-label">药物列表</span><span class="detail-value">${connectedDrugs.slice(0, 5).join(', ')}${connectedDrugs.length > 5 ? '...' : ''}</span></div>`;

            // 显示社区信息
            if (this.showCommunities && d.community !== undefined && d.community >= 0) {
                const communityColor = COMMUNITY_COLORS[d.community % COMMUNITY_COLORS.length];
                html += `<div class="detail-row"><span class="detail-label">所属集群</span><span class="detail-value"><span style="display:inline-block;width:12px;height:12px;background:${communityColor};border-radius:2px;margin-right:4px;vertical-align:middle;"></span>集群${d.community}</span></div>`;
            }
        }

        html += `</div>`;
        detailContent.innerHTML = html;
    },

    /**
     * 节点鼠标悬停
     */
    onNodeMouseOver(event, d) {
        const tooltip = document.getElementById('node-tooltip');
        tooltip.innerHTML = `
            <h4>${d.id}</h4>
            <p>类型: ${d.node_type === 'drug' ? '药物' : '症状'}</p>
            <p>科室: ${d.department || '未知'}</p>
            <p>点击查看详情</p>
        `;
        tooltip.style.display = 'block';
        tooltip.style.left = (event.pageX + 15) + 'px';
        tooltip.style.top = (event.pageY - 10) + 'px';
    },

    /**
     * 节点鼠标移出
     */
    onNodeMouseOut() {
        const tooltip = document.getElementById('node-tooltip');
        tooltip.style.display = 'none';
    },

    /**
     * 重置缩放
     */
    resetZoom() {
        if (this.svg && this.zoom) {
            this.svg.transition()
                .duration(750)
                .call(this.zoom.transform, d3.zoomIdentity);
        }
    },

    /**
     * 清理渲染
     */
    clear() {
        if (this.simulation) {
            this.simulation.stop();
            this.simulation = null;
        }

        if (this.svg) {
            this.svg.selectAll('*').remove();
        }
    }
};

// 导出为全局变量
window.GraphRenderer = GraphRenderer;
