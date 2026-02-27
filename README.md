# ArXiv 论文自动筛选工具

[English Version](./README_EN.md)

每日自动获取 arXiv cs.CV (Computer Vision and Pattern Recognition) 类别的最新论文，使用大模型 API 智能筛选与用户研究方向最相关的论文，并通过邮件发送精选结果。

## 功能特性

- 自动从 RSS Feed 获取最新论文
- 使用大模型 API 智能分析论文相关性
- 从相关性、创新性、学术价值三个维度评分
- 自动翻译论文标题和摘要为中文
- 生成每日总结（评价整体质量和相关性）
- 输出 Markdown 和 HTML 格式报告
- 支持 SMTP 邮件发送（Markdown 附件 + HTML 正文）
- 支持定时任务（每天 10:00 自动执行）
- 支持多种 OpenAI 兼容的 API 服务

## 研究方向

本工具针对以下研究方向进行论文筛选：

1. **视觉语言模型** (Vision-Language Models, VLMs)
   - CLIP、BLIP、LLaVA、Qwen-VL 等模型

2. **视觉推理思维链** (Visual Chain-of-Thought Reasoning, VCoT)
   - 多步视觉推理、思维链可视化

3. **增强视觉语言模型的视觉能力，降低语言偏见**
   - 减少对象幻觉、提升视觉感知、平衡视觉-语言模态

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 config.yaml

复制并编辑 `config.yaml` 文件：

```yaml
# RSS订阅源配置
rss_feeds:
  url: "https://papers.cool/arxiv/cs.CV/feed"
  research_areas:
    - "视觉语言模型 (Vision-Language Models, VLMs)"
    - "视觉推理思维链 (Visual Chain-of-Thought Reasoning, VCoT)"
    - "增强视觉语言模型的视觉能力，降低语言偏见"

# OpenAI API配置
openai:
  api_key: "your-api-key"
  base_url: "https://api.siliconflow.cn/v1"
  model: "deepseek-ai/DeepSeek-V3.2"

# 邮件配置
email:
  smtp_server: "smtp.163.com"
  smtp_port: 465
  sender_email: "your-email@163.com"
  sender_password: "your-password"
  recipient_email: "recipient@example.com"

# 论文筛选配置
paper_filter:
  top_k: 10
  save_to_file: true
  schedule_time: "10:00"
```

### 3. 运行工具

#### 方式一：立即执行一次

```bash
python arxiv_paper_filter.py --run-now
```

#### 方式二：启动定时任务（每天 10:00 自动执行）

```bash
python arxiv_paper_filter.py --schedule
```

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--config` | 配置文件路径 | config.yaml |
| `--run-now` | 立即执行一次 | - |
| `--schedule` | 启动定时任务 | - |

## 输出示例

### Markdown 输出

- 每日总结
- 研究方向
- 精选论文列表（含中文标题、评分、推荐理由、摘要）

### 邮件内容

- HTML 格式邮件正文（美观排版）
- Markdown 附件（方便保存和分享）

## 项目结构

```
.
├── arxiv_paper_filter.py   # 主程序
├── config.yaml             # 配置文件
├── requirements.txt        # 依赖
└── README.md               # 本文档
```

## 依赖

- openai
- feedparser
- schedule
- pyyaml

## 注意事项

1. 请妥善保管 API 密钥和邮件密码，不要提交到公开仓库
2. 首次运行建议使用 `--run-now` 测试配置是否正确
3. 定时任务会持续运行，按 Ctrl+C 可停止

## 贡献

本项目非常感谢：https://papers.cool/ 提供的 RSS 服务！
欢迎提交 Pull Request 改进本项目！