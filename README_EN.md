# ArXiv Paper Filter

[中文版本](./README.md)

Automatically fetch the latest papers from arXiv cs.CV (Computer Vision and Pattern Recognition) category, use LLM API to intelligently filter the most relevant papers to your research interests, and send the selected results via email.

## Features

- Automatically fetch latest papers from RSS Feed
- Use LLM API to intelligently analyze paper relevance
- Score papers from three dimensions: relevance, innovation, and academic value
- Automatically translate paper titles and abstracts to Chinese
- Generate daily summary (evaluating overall quality and relevance)
- Output Markdown and HTML format reports
- Support SMTP email sending (Markdown attachment + HTML body)
- Support scheduled tasks (auto-run at 10:00 daily)
- Support multiple OpenAI-compatible API services

## Research Areas

This tool filters papers for the following research areas:

1. **Vision-Language Models (VLMs)**
   - CLIP, BLIP, LLaVA, Qwen-VL, etc.

2. **Visual Chain-of-Thought Reasoning (VCoT)**
   - Multi-step visual reasoning, chain-of-thought visualization

3. **Enhancing Visual Capabilities & Reducing Language Bias in VLMs**
   - Reducing object hallucination, improving visual perception, balancing visual-language modalities

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure config.yaml

Copy and edit the `config.yaml` file:

```yaml
# RSS Feed Configuration
rss_feeds:
  url: "https://papers.cool/arxiv/cs.CV/feed"
  research_areas:
    - "Vision-Language Models (VLMs)"
    - "Visual Chain-of-Thought Reasoning (VCoT)"
    - "Enhancing Visual Capabilities & Reducing Language Bias"

# OpenAI API Configuration
openai:
  api_key: "your-api-key"
  base_url: "https://api.siliconflow.cn/v1"
  model: "deepseek-ai/DeepSeek-V3.2"

# Email Configuration
email:
  smtp_server: "smtp.163.com"
  smtp_port: 465
  sender_email: "your-email@163.com"
  sender_password: "your-password"
  recipient_email: "recipient@example.com"

# Paper Filter Configuration
paper_filter:
  top_k: 10
  save_to_file: true
  schedule_time: "10:00"
```

### 3. Run the Tool

#### Option 1: Run Once Immediately

```bash
python arxiv_paper_filter.py --run-now
```

#### Option 2: Start Scheduled Task (Auto-run at 10:00 Daily)

```bash
python arxiv_paper_filter.py --schedule
```

## Command Line Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--config` | Config file path | config.yaml |
| `--run-now` | Run once immediately | - |
| `--schedule` | Start scheduled task | - |

## Output Example

### Markdown Output

- Daily summary
- Research areas
- Selected papers list (with Chinese titles, scores, recommendation reasons, abstracts)

### Email Content

- HTML format email body (beautifully formatted)
- Markdown attachment (easy to save and share)

## Project Structure

```
.
├── arxiv_paper_filter.py   # Main program
├── config.yaml             # Configuration file
├── requirements.txt        # Dependencies
└── README_EN.md               # This file
```

## Dependencies

- openai
- feedparser
- schedule
- pyyaml

## Notes

1. Please keep your API key and email password safe, do not commit to public repositories
2. It is recommended to use `--run-now` to test the configuration before running scheduled tasks
3. The scheduled task will continue to run, press Ctrl+C to stop

## Contributions

This project greatly thanks https://papers.cool/ for providing the RSS service!
Welcome to submit Pull Requests to improve this project!