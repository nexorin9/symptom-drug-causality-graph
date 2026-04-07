/**
 * 症状-药物因果图谱超适应症预警系统 - CLI管理工具
 * 提供 extract、build-graph、detect、report 等命令
 */
import { Command, InvalidOptionArgumentError } from 'commander';
import axios, { AxiosError } from 'axios';
import Table from 'cli-table3';
import chalk from 'chalk';

const API_BASE_URL = process.env.API_BASE_URL || 'http://localhost:8000';

// 重试配置
const MAX_RETRIES = 3;
const RETRY_DELAY_MS = 1000;

// 参数验证函数
function validateRecordId(id: string): boolean {
  if (!id || id.trim().length === 0) return false;
  if (id.length > 100) return false;
  return /^[\w\-]+$/.test(id);
}

function validateDepartment(dept: string): boolean {
  if (!dept || dept.trim().length === 0) return false;
  if (dept.length > 50) return false;
  return /^[\u4e00-\u9fa5a-zA-Z0-9]+$/.test(dept);
}

function validatePositiveInteger(value: string, name: string): number {
  const num = parseInt(value, 10);
  if (isNaN(num) || num < 0) {
    throw new InvalidOptionArgumentError(`${name} 必须是正整数`);
  }
  return num;
}

function validatePositiveFloat(value: string, name: string): number {
  const num = parseFloat(value);
  if (isNaN(num) || num < 0) {
    throw new InvalidOptionArgumentError(`${name} 必须是正数`);
  }
  return num;
}

// 友好错误处理
function handleError(error: unknown, context?: string): void {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: string }>;
    if (axiosError.code === 'ECONNREFUSED') {
      console.error(chalk.red(`✗ 无法连接到API服务 (${API_BASE_URL})`));
      console.error(chalk.yellow('  请确保API服务已启动: npm run start 或 python api_server.py'));
    } else if (axiosError.code === 'ETIMEDOUT' || axiosError.code === 'ECONNABORTED') {
      console.error(chalk.red(`✗ API请求超时`));
      console.error(chalk.yellow('  请检查网络连接或增加超时时间'));
    } else if (axiosError.response) {
      console.error(chalk.red(`✗ API错误 (${axiosError.response.status}): ${axiosError.response.data?.detail || axiosError.message}`));
    } else {
      console.error(chalk.red(`✗ 网络错误: ${axiosError.message}`));
    }
  } else if (error instanceof InvalidOptionArgumentError) {
    console.error(chalk.red(`✗ 参数错误: ${error.message}`));
  } else if (error instanceof Error) {
    console.error(chalk.red(`✗ 错误: ${error.message}`));
  } else {
    console.error(chalk.red('✗ 未知错误'));
  }
  if (context) {
    console.error(chalk.gray(`  上下文: ${context}`));
  }
  process.exit(1);
}

// 带重试的API请求
async function apiWithRetry<T>(
  request: () => Promise<T>,
  context?: string
): Promise<T> {
  let lastError: unknown;

  for (let attempt = 1; attempt <= MAX_RETRIES; attempt++) {
    try {
      return await request();
    } catch (error) {
      lastError = error;

      if (axios.isAxiosError(error)) {
        const axiosError = error as AxiosError;
        // 仅对网络错误和5xx服务器错误重试
        const isRetryable =
          axiosError.code === 'ECONNREFUSED' ||
          axiosError.code === 'ETIMEDOUT' ||
          axiosError.code === 'ECONNRESET' ||
          (axiosError.response?.status ?? 0) >= 500;

        if (!isRetryable || attempt === MAX_RETRIES) {
          handleError(error, context);
        }
      } else {
        handleError(error, context);
      }

      if (attempt < MAX_RETRIES) {
        const delay = RETRY_DELAY_MS * Math.pow(2, attempt - 1);
        console.warn(chalk.yellow(`  重试中... (${attempt}/${MAX_RETRIES}, 等待 ${delay}ms)`));
        await new Promise(resolve => setTimeout(resolve, delay));
      }
    }
  }

  handleError(lastError, context);
  throw lastError; // unreachable
}

// API客户端
const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
});

// 添加请求拦截器（用于调试）
api.interceptors.request.use((config) => {
  if (process.env.DEBUG === 'true') {
    console.error(chalk.gray(`[DEBUG] ${config.method?.toUpperCase()} ${config.url}`));
  }
  return config;
});

// 健康检查命令
async function healthCheck(): Promise<boolean> {
  try {
    const response = await apiWithRetry(() => api.get('/health'), '健康检查');
    console.log(chalk.green('✓ API服务正常'));
    console.log(`  药品库: ${response.data.drugs_loaded} 种`);
    console.log(`  图谱节点: ${response.data.graph_nodes}`);
    console.log(`  图谱边数: ${response.data.graph_edges}`);
    return true;
  } catch {
    console.error(chalk.red('✗ API服务不可用，请确保服务器已启动'));
    return false;
  }
}

// 创建主命令
const program = new Command();

program
  .name('symptom-drug-cli')
  .description('症状-药物因果图谱超适应症预警系统 CLI 管理工具\n提供从病历中抽取SVO三元组、构建因果图谱、检测超适应症用药等功能')
  .version('1.0.0')
  .option('-v, --verbose', '输出调试信息')
  .hook('preAction', (thisCommand) => {
    if (thisCommand.opts().verbose) {
      process.env.DEBUG = 'true';
    }
  })
  .addHelpText('after', `
环境变量:
  API_BASE_URL  API服务地址（默认: http://localhost:8000）
  DEBUG         启用调试模式（设为true）

示例:
  $ cli health                              # 检查服务健康状态
  $ cli extract -t "头痛服用布洛芬" -d 内科  # 抽取三元组
  $ cli build-graph -f data.json           # 构建图谱
  $ cli detect -n 50                       # 检测超适应症
  $ cli report -o result.json             # 生成报告

文档: https://github.com/your-repo/symptom-drug-causality-graph`);

// health 命令
program
  .command('health')
  .description('检查API服务健康状态')
  .addHelpText('after', `
示例:
  $ cli health
  $ cli health --verbose`)
  .action(async () => {
    const ok = await healthCheck();
    if (!ok) process.exit(1);
  });

// extract 命令
program
  .command('extract')
  .description('从病历文本抽取SVO三元组')
  .requiredOption('-t, --text <text>', '病历文本内容（必填）')
  .requiredOption('-d, --department <department>', '科室名称（必填）')
  .option('-r, --record-id <id>', '病历ID')
  .addHelpText('after', `
示例:
  $ cli extract -t "患者主诉头痛，服用布洛芬后缓解" -d 心内科
  $ cli extract --text "咳嗽3天" --department 呼吸内科 --record-id REC001
  $ cli extract -t "发热" -d 内科 -r REC002 --verbose`)
  .action(async (options) => {
    try {
      // 参数验证
      if (!options.text || options.text.trim().length === 0) {
        throw new InvalidOptionArgumentError('病历文本不能为空');
      }
      if (options.text.length > 50000) {
        throw new InvalidOptionArgumentError('病历文本过长（最大50000字符）');
      }
      if (!validateDepartment(options.department)) {
        throw new InvalidOptionArgumentError(`科室名称格式不正确: ${options.department}`);
      }
      if (options.recordId && !validateRecordId(options.recordId)) {
        throw new InvalidOptionArgumentError(`病历ID格式不正确: ${options.recordId}（只能包含字母、数字、下划线、横线）`);
      }

      console.log(chalk.blue('正在抽取...'));
      const response = await apiWithRetry(
        () => api.post('/extract', {
          text: options.text,
          department: options.department,
          record_id: options.recordId || undefined,
        }),
        'SVO三元组抽取'
      );

      const result = response.data;
      console.log(chalk.green('✓ 抽取成功'));
      console.log(`  病历ID: ${result.record_id}`);
      console.log(`  处理时间: ${result.processing_time.toFixed(2)}s`);
      console.log(`  三元组数量: ${result.triplets.length}`);

      if (result.triplets.length > 0) {
        console.log(chalk.cyan('\n抽取的三元组:'));
        const table = new Table({
          head: ['症状', '药物', '关系', '科室', '置信度'],
          colWidths: [20, 20, 15, 15, 10],
        });
        result.triplets.forEach((t: any) => {
          table.push([
            t.symptom || '-',
            t.drug || '-',
            t.relation || '-',
            t.department || '-',
            t.confidence?.toFixed(2) || '-',
          ]);
        });
        console.log(table.toString());
      }

      if (result.error) {
        console.warn(chalk.yellow(`警告: ${result.error}`));
      }
    } catch (error) {
      handleError(error);
    }
  });

// build-graph 命令
program
  .command('build-graph')
  .description('构建或更新因果图谱')
  .option('-f, --file <path>', '病历JSON文件路径（相对于data目录）')
  .option('-d, --department <dept>', '科室筛选')
  .option('--reset', '重置现有图谱')
  .addHelpText('after', `
示例:
  $ cli build-graph                              # 使用已有数据构建
  $ cli build-graph -f medical_records.json      # 指定病历文件
  $ cli build-graph -d 心内科                     # 仅构建心内科子图
  $ cli build-graph --reset                      # 重置并重新构建
  $ cli build-graph -d 呼吸内科 --reset --verbose`)
  .action(async (options) => {
    try {
      // 参数验证
      if (options.department && !validateDepartment(options.department)) {
        throw new InvalidOptionArgumentError(`科室名称格式不正确: ${options.department}`);
      }
      if (options.file && options.file.length > 255) {
        throw new InvalidOptionArgumentError('文件路径过长');
      }

      console.log(chalk.blue('正在构建图谱...'));

      const requestData: any = {};
      if (options.file) requestData.medical_records_path = options.file;
      if (options.department) requestData.department = options.department;
      if (options.reset) requestData.reset = true;

      const response = await apiWithRetry(
        () => api.post('/graph/build', requestData),
        '图谱构建'
      );

      console.log(chalk.green('✓ 图谱构建成功'));
      console.log(`  ${response.data.message}`);

      const stats = response.data.graph_stats;
      console.log(`\n图谱统计:`);
      console.log(`  总节点数: ${stats.total_nodes}`);
      console.log(`  总边数: ${stats.total_edges}`);
      console.log(`  症状节点: ${stats.symptom_nodes}`);
      console.log(`  药物节点: ${stats.drug_nodes}`);
      console.log(`  涉及科室: ${stats.departments.join(', ')}`);
      console.log(`  密度: ${stats.density.toFixed(4)}`);
    } catch (error) {
      handleError(error);
    }
  });

// detect 命令
program
  .command('detect')
  .description('运行超适应症用药检测')
  .option('-n, --top-n <number>', '返回前N个信号', '20')
  .option('--min-freq <number>', '最小频次阈值', '1')
  .option('--min-score <number>', '最小异常分数阈值', '0')
  .option('-d, --department <dept>', '科室筛选')
  .addHelpText('after', `
示例:
  $ cli detect                               # 检测前20个信号
  $ cli detect -n 50                          # 检测前50个
  $ cli detect --min-freq 3                  # 最小频次3
  $ cli detect --min-score 0.5               # 最小异常分数0.5
  $ cli detect -d 心内科                      # 仅检测心内科
  $ cli detect -n 30 -d 呼吸内科 --verbose   # 组合使用`)
  .action(async (options) => {
    try {
      // 参数验证
      const topN = validatePositiveInteger(options.topN || '20', 'top-n');
      const minFreq = validatePositiveInteger(options.minFreq || '1', 'min-freq');
      const minScore = validatePositiveFloat(options.minScore || '0', 'min-score');

      if (options.department && !validateDepartment(options.department)) {
        throw new InvalidOptionArgumentError(`科室名称格式不正确: ${options.department}`);
      }

      if (topN > 1000) {
        throw new InvalidOptionArgumentError('top-n 不能超过1000');
      }

      console.log(chalk.blue('正在检测超适应症信号...'));

      const params: any = {};
      params.top_n = topN;
      params.min_frequency = minFreq;
      params.min_anomaly_score = minScore;
      if (options.department) params.department = options.department;

      const response = await apiWithRetry(
        () => api.post('/detect/off-label', params),
        '超适应症检测'
      );

      const result = response.data;
      console.log(chalk.green('✓ 检测完成'));
      console.log(`  总信号数: ${result.total_signals}`);
      console.log(`  超适应症信号: ${result.off_label_signals}`);
      console.log(`  高风险阈值: ${result.high_risk_threshold.toFixed(4)}`);

      if (result.high_risk_signals.length > 0) {
        console.log(chalk.red('\n⚠ 高风险信号:'));
        const table = new Table({
          head: ['药物', '症状', '科室', '频次', '异常分', '说明'],
          colWidths: [18, 18, 12, 8, 10, 25],
        });
        result.high_risk_signals.forEach((s: any) => {
          table.push([
            s.drug_name || '-',
            s.symptom || '-',
            s.department || '-',
            s.frequency || 0,
            s.anomaly_score?.toFixed(4) || '-',
            s.is_indicated ? '适应症内' : '⚠ 超适应症',
          ]);
        });
        console.log(table.toString());
      }
    } catch (error) {
      handleError(error);
    }
  });

// report 命令
program
  .command('report')
  .description('生成CLI报告表格')
  .option('-n, --top-n <number>', '信号数量', '20')
  .option('-d, --department <dept>', '科室筛选')
  .option('-o, --output <path>', '输出文件路径（JSON格式）')
  .addHelpText('after', `
示例:
  $ cli report                               # 生成前20个信号报告
  $ cli report -n 50                         # 生成前50个
  $ cli report -d 心内科                     # 仅生成心内科报告
  $ cli report -o report.json               # 保存到文件
  $ cli report -n 30 -d 呼吸内科 -o rpt.json --verbose`)
  .action(async (options) => {
    try {
      // 参数验证
      const topN = validatePositiveInteger(options.topN || '20', 'top-n');

      if (options.department && !validateDepartment(options.department)) {
        throw new InvalidOptionArgumentError(`科室名称格式不正确: ${options.department}`);
      }
      if (options.output && options.output.length > 255) {
        throw new InvalidOptionArgumentError('输出文件路径过长');
      }
      if (topN > 1000) {
        throw new InvalidOptionArgumentError('top-n 不能超过1000');
      }

      console.log(chalk.blue('正在获取信号列表...'));

      const params: any = { top_n: topN };
      if (options.department) params.department = options.department;

      const response = await apiWithRetry(
        () => api.get('/signals', { params }),
        '报告生成'
      );
      const result = response.data;

      console.log(chalk.green('✓ 报告生成成功'));
      console.log(`\n=== 症状-药物因果图谱检测报告 ===`);
      console.log(`总信号数: ${result.total_signals}`);
      console.log(`超适应症信号: ${result.off_label_signals}`);
      console.log(`高风险阈值: ${result.high_risk_threshold.toFixed(4)}`);

      // 适应症内信号
      const indicatedSignals = result.all_signals.filter((s: any) => s.is_indicated);
      const offLabelSignals = result.all_signals.filter((s: any) => !s.is_indicated);

      console.log(chalk.cyan('\n【适应症内信号】'));
      if (indicatedSignals.length > 0) {
        const table = new Table({
          head: ['药物', '症状', '科室', '频次', 'PageRank', '异常分'],
          colWidths: [20, 20, 12, 8, 10, 10],
        });
        indicatedSignals.forEach((s: any) => {
          table.push([
            s.drug_name || '-',
            s.symptom || '-',
            s.department || '-',
            s.frequency || 0,
            s.pagerank_score?.toFixed(4) || '-',
            s.anomaly_score?.toFixed(4) || '-',
          ]);
        });
        console.log(table.toString());
      } else {
        console.log('  无');
      }

      console.log(chalk.red('\n【超适应症信号】'));
      if (offLabelSignals.length > 0) {
        const table = new Table({
          head: ['药物', '症状', '科室', '频次', 'PageRank', '异常分', '证据'],
          colWidths: [18, 18, 10, 6, 8, 8, 20],
        });
        offLabelSignals.forEach((s: any) => {
          table.push([
            s.drug_name || '-',
            s.symptom || '-',
            s.department || '-',
            s.frequency || 0,
            s.pagerank_score?.toFixed(4) || '-',
            s.anomaly_score?.toFixed(4) || '-',
            (s.evidence || []).slice(0, 2).join('; '),
          ]);
        });
        console.log(table.toString());
      } else {
        console.log('  无');
      }

      // 输出到文件
      if (options.output) {
        const fs = require('fs');
        const outputData = {
          generated_at: new Date().toISOString(),
          total_signals: result.total_signals,
          off_label_signals: result.off_label_signals,
          high_risk_threshold: result.high_risk_threshold,
          all_signals: result.all_signals,
        };
        fs.writeFileSync(options.output, JSON.stringify(outputData, null, 2));
        console.log(chalk.green(`\n报告已保存到: ${options.output}`));
      }
    } catch (error) {
      handleError(error);
    }
  });

// graph-stats 命令
program
  .command('graph-stats')
  .description('获取图谱统计信息')
  .addHelpText('after', `
示例:
  $ cli graph-stats
  $ cli graph-stats --verbose`)
  .action(async () => {
    try {
      const response = await apiWithRetry(
        () => api.get('/graph/stats'),
        '图谱统计查询'
      );
      const stats = response.data;

      console.log(chalk.green('✓ 图谱统计信息'));
      console.log(`\n=== 图谱统计 ===`);
      console.log(`总节点数: ${stats.total_nodes}`);
      console.log(`总边数: ${stats.total_edges}`);
      console.log(`症状节点: ${stats.symptom_nodes}`);
      console.log(`药物节点: ${stats.drug_nodes}`);
      console.log(`涉及科室: ${stats.departments.join(', ')}`);
      console.log(`密度: ${stats.density.toFixed(4)}`);
      console.log(`平均度数: ${stats.avg_degree.toFixed(2)}`);
      console.log(`最大度数: ${stats.max_degree}`);

      console.log(chalk.cyan('\n连接最多的药物:'));
      stats.most_connected_drugs.slice(0, 5).forEach((d: any, i: number) => {
        console.log(`  ${i + 1}. ${d.name} (度数: ${d.degree})`);
      });

      console.log(chalk.cyan('\n连接最多的症状:'));
      stats.most_connected_symptoms.slice(0, 5).forEach((s: any, i: number) => {
        console.log(`  ${i + 1}. ${s.name} (度数: ${s.degree})`);
      });
    } catch (error) {
      handleError(error);
    }
  });

// 解析命令行参数
program.parse(process.argv);
