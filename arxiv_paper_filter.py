#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ArXiv 论文自动筛选工具
每日10点自动获取cs.CV类别论文，使用大模型API筛选与研究方向最相关的10篇论文
通过SMTP发送邮件，包含Markdown附件和HTML正文

"""

import os
import json
import feedparser
import schedule
import time
import smtplib
import yaml
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from openai import OpenAI


@dataclass
class Paper:
    """论文数据结构"""
    title: str
    arxiv_id: str
    arxiv_url: str
    authors: List[str]
    summary: str
    published: str
    
    def to_dict(self) -> Dict:
        return asdict(self)


class ArxivPaperFilter:
    """ArXiv论文筛选器"""
    
    RSS_URL = "https://papers.cool/arxiv/cs.CV/feed"
    
    RESEARCH_AREAS = [
        "视觉语言模型 (Vision-Language Models, VLMs)",
        "视觉推理思维链 (Visual Chain-of-Thought Reasoning, VCoT)",
        "增强视觉语言模型的视觉能力，降低语言偏见 (Enhancing Visual Capabilities & Reducing Language Bias)"
    ]
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化筛选器
        
        Args:
            config_path: YAML配置文件路径
        """
        self.config = self._load_config(config_path)
        
        openai_config = self.config['openai']
        self.api_key = openai_config['api_key']
        self.base_url = openai_config.get('base_url', 'https://api.openai.com/v1')
        self.model = openai_config.get('model', 'gpt-4o')
        
        rss_feeds = self.config.get('rss_feeds', {})
        if rss_feeds:
            self.RSS_URL = rss_feeds.get('url', "https://papers.cool/arxiv/cs.CV/feed")
            self.RESEARCH_AREAS = rss_feeds.get('research_areas', [
                "视觉语言模型 (Vision-Language Models, VLMs)",
                "视觉推理思维链 (Visual Chain-of-Thought Reasoning, VCoT)",
                "增强视觉语言模型的视觉能力，降低语言偏见 (Enhancing Visual Capabilities & Reducing Language Bias)"
            ])
        else:
            self.RSS_URL = "https://papers.cool/arxiv/cs.CV/feed"
            self.RESEARCH_AREAS = [
                "视觉语言模型 (Vision-Language Models, VLMs)",
                "视觉推理思维链 (Visual Chain-of-Thought Reasoning, VCoT)",
                "增强视觉语言模型的视觉能力，降低语言偏见 (Enhancing Visual Capabilities & Reducing Language Bias)"
            ]

        if not self.api_key:
            raise ValueError("API密钥未配置，请检查config.yaml文件")
        
        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
        
        email_config = self.config['email']
        self.smtp_server = email_config['smtp_server']
        self.smtp_port = email_config['smtp_port']
        self.sender_email = email_config['sender_email']
        self.sender_password = email_config['sender_password']
        self.recipient_email = email_config['recipient_email']
        
        paper_config = self.config.get('paper_filter', {})
        self.top_k = paper_config.get('top_k', 10)
        self.save_to_file = paper_config.get('save_to_file', True)
    
    def _load_config(self, config_path: str) -> Dict:
        """加载YAML配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"配置文件未找到: {config_path}")
        except yaml.YAMLError as e:
            raise ValueError(f"YAML配置文件解析错误: {e}")
    
    def fetch_papers(self, max_retries: int = 3) -> Tuple[List[Paper], bool]:
        """
        从RSS Feed获取论文列表（带重试机制）
        
        Args:
            max_retries: 最大重试次数
            
        Returns:
            (论文列表, 是否成功获取)
        """
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 正在获取论文列表...")
        
        for attempt in range(1, max_retries + 1):
            try:
                print(f"尝试获取 ({attempt}/{max_retries})...")
                feed = feedparser.parse(self.RSS_URL)
                
                if feed.bozo:
                    print(f"RSS解析警告: {feed.bozo_exception}")
                    if attempt < max_retries:
                        time.sleep(2)
                        continue
                
                papers = []
                
                for entry in feed.entries:
                    authors = [author.name for author in entry.get('authors', [])]
                    arxiv_id = entry.id.split('/')[-1]
                    
                    paper = Paper(
                        title=entry.title,
                        arxiv_id=arxiv_id,
                        arxiv_url=f"https://arxiv.org/abs/{arxiv_id}",
                        authors=authors,
                        summary=entry.summary,
                        published=entry.get('updated', entry.get('published', ''))
                    )
                    papers.append(paper)
                
                if papers:
                    print(f"成功获取 {len(papers)} 篇论文")
                    return papers, True
                else:
                    print(f"未获取到论文，准备重试...")
                    if attempt < max_retries:
                        time.sleep(2)
                        
            except Exception as e:
                print(f"获取失败 (尝试 {attempt}/{max_retries}): {e}")
                if attempt < max_retries:
                    time.sleep(2)
        
        print(f"❌ 经过 {max_retries} 次尝试后仍无法获取论文")
        return [], False
    
    def analyze_papers_with_llm(self, papers: List[Paper], top_k: int = 10) -> List[Dict]:
        """
        使用大模型分析论文并筛选最相关的top_k篇
        """
        print(f"正在使用 {self.model} 分析论文相关性...")
        
        papers_text = "\n\n".join([
            f"[论文 {i+1}]\n标题: {p.title}\n摘要: {p.summary}"
            for i, p in enumerate(papers)
        ])
        
        system_prompt = f"""你是一位专业的计算机视觉和人工智能研究专家。你的任务是从一批ArXiv论文中，筛选出与用户研究方向最相关的论文。

用户的研究方向包括：
1. 视觉语言模型 (Vision-Language Models, VLMs) - 如CLIP、BLIP、LLaVA、Qwen-VL等
2. 视觉推理思维链 (Visual Chain-of-Thought Reasoning, VCoT) - 多步视觉推理、思维链可视化
3. 增强视觉语言模型的视觉能力，降低模型偏向于语言偏见 - 减少幻觉、提升视觉感知、平衡视觉-语言模态

评估标准：
- 相关性 (40%): 论文主题与研究方向的匹配程度
- 创新性 (30%): 方法的新颖性和技术贡献
- 学术价值 (30%): 对领域的潜在影响和实用价值

请严格按照JSON格式输出，不要包含任何其他解释性文字。输出格式如下：
{{
  "selected_papers": [
    {{
      "index": 1,
      "relevance_score": 95,
      "innovation_score": 88,
      "academic_score": 90,
      "overall_score": 91,
      "reason": "该论文提出了新的视觉语言模型架构，直接解决了语言偏见问题..."
    }},
    ...
  ]
}}

注意：
- 必须从提供的论文中选择恰好{top_k}篇
- index对应输入论文的序号（从1开始）
- 分数范围为0-100
- reason必须用中文简要说明理由（100字以内）"""

        user_prompt = f"""请从以下{len(papers)}篇论文中，选出最符合研究方向的{top_k}篇论文：

{papers_text}

请输出JSON格式的结果。"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=4000
            )
            
            content = response.choices[0].message.content
            
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            result = json.loads(content.strip())
            
            selected_papers = []
            for item in result["selected_papers"]:
                idx = item["index"] - 1
                if 0 <= idx < len(papers):
                    paper_data = papers[idx].to_dict()
                    paper_data.update({
                        "relevance_score": item.get("relevance_score", 0),
                        "innovation_score": item.get("innovation_score", 0),
                        "academic_score": item.get("academic_score", 0),
                        "overall_score": item.get("overall_score", 0),
                        "selection_reason": item.get("reason", "")
                    })
                    selected_papers.append(paper_data)
            
            return selected_papers
            
        except Exception as e:
            print(f"LLM分析出错: {e}")
            return [p.to_dict() for p in papers[:top_k]]
    
    def translate_abstracts_to_chinese(self, papers: List[Dict]) -> Tuple[List[Dict], str]:
        """
        使用大模型将论文摘要翻译为中文
        
        Args:
            papers: 论文列表（包含英文摘要）
            
        Returns:
            (翻译后的论文列表, 每日总结)
        """
        print("正在将摘要翻译为中文...")
        
        translated_papers = []
        translated_titles = []
        
        for paper in papers:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是一位专业的学术翻译专家。请将以下论文摘要翻译为中文，保持专业术语准确，语言流畅自然。"},
                        {"role": "user", "content": f"请翻译以下论文摘要为中文：\n\n{paper['summary']}"}
                    ],
                    temperature=0.3,
                    max_tokens=1000
                )
                
                translated_summary = response.choices[0].message.content
                paper['summary'] = translated_summary
                print(f"  ✓ {paper['title'][:50]}... 摘要已翻译")
                
            except Exception as e:
                print(f"  ✗ 摘要翻译失败: {e}")
            
            translated_papers.append(paper)
        
        print("\n正在生成每日总结...")
        try:
            papers_summary_text = "\n\n".join([
                f"[论文 {i+1}]\n标题: {p['title']}\n综合评分: {p.get('overall_score', 0)}\n相关性: {p.get('relevance_score', 0)}\n创新性: {p.get('innovation_score', 0)}\n学术价值: {p.get('academic_score', 0)}"
                for i, p in enumerate(translated_papers)
            ])
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一位专业的计算机视觉研究专家。请根据以下10篇精选论文的评分信息，生成一份不超过500字的每日总结，评价整体质量、创新性和学术性，以及与研究方向的相关性。"},
                    {"role": "user", "content": f"请为以下10篇论文生成每日总结（不超过500字）：\n\n{papers_summary_text}"}
                ],
                temperature=0.5,
                max_tokens=800
            )
            
            daily_summary = response.choices[0].message.content
            print("  ✓ 每日总结已生成")
            
        except Exception as e:
            print(f"  ✗ 每日总结生成失败: {e}")
            daily_summary = "今日论文筛选已完成，但由于技术问题无法生成详细总结。请查看详细论文信息了解更多信息。"
        
        return translated_papers, daily_summary
    
    def translate_titles_to_chinese(self, papers: List[Dict]) -> List[Dict]:
        """
        使用大模型将论文标题翻译为中文
        
        Args:
            papers: 论文列表
            
        Returns:
            添加中文标题后的论文列表
        """
        print("正在将标题翻译为中文...")
        
        for i, paper in enumerate(papers):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是一位专业的学术翻译专家。请将论文标题翻译为简洁准确的中文，保持专业术语准确。"},
                        {"role": "user", "content": f"请将以下论文标题翻译为中文：\n\n{paper['title']}"}
                    ],
                    temperature=0.3,
                    max_tokens=200
                )
                
                translated_title = response.choices[0].message.content
                paper['translated_title'] = translated_title
                print(f"  ✓ {i+1}/10 标题已翻译")
                
            except Exception as e:
                print(f"  ✗ 标题翻译失败 ({i+1}): {e}")
                paper['translated_title'] = paper['title']
        
        return papers
    
    def generate_markdown(self, papers: List[Dict], daily_summary: str = "") -> str:
        """生成Markdown格式文档"""
        lines = []
        
        lines.append(f"# 📚 ArXiv cs.CV 每日论文精选")
        lines.append("")
        lines.append(f"**📅 日期**: {datetime.now().strftime('%Y年%m月%d日')}")
        lines.append(f"**🎯 精选数量**: {len(papers)}篇")
        lines.append("")
        
        if daily_summary:
            lines.append("## 📊 每日总结")
            lines.append("")
            lines.append(daily_summary)
            lines.append("")
            lines.append("---")
            lines.append("")
        
        lines.append("## 🎯 研究方向")
        lines.append("")
        for i, area in enumerate(self.RESEARCH_AREAS, 1):
            lines.append(f"{i}. {area}")
        lines.append("")
        
        lines.append("---")
        lines.append("")
        
        lines.append(f"## 📖 精选论文 (共{len(papers)}篇)")
        lines.append("")
        
        for i, paper in enumerate(papers, 1):
            lines.append(f"### 【{i}】 {paper['title']}")
            lines.append("")
            
            if paper.get('translated_title'):
                lines.append(f"**🇨🇳 中文标题**: {paper['translated_title']}")
                lines.append("")
            
            lines.append(f"**⭐ 综合评分**: {paper.get('overall_score', 'N/A')}/100")
            lines.append("")
            lines.append(f"| 相关性 | 创新性 | 学术价值 |")
            lines.append(f"|--------|--------|----------|")
            lines.append(f"| {paper.get('relevance_score', 'N/A')} | {paper.get('innovation_score', 'N/A')} | {paper.get('academic_score', 'N/A')} |")
            lines.append("")
            
            if paper.get('selection_reason'):
                lines.append(f"💡 **推荐理由**: {paper['selection_reason']}")
                lines.append("")
            
            lines.append(f"🔗 **[ArXiv链接]({paper['arxiv_url']})**")
            lines.append("")
            lines.append(f"👥 **作者**: {', '.join(paper['authors'][:5])}")
            if len(paper['authors']) > 5:
                lines.append(f"   *等共{len(paper['authors'])}位作者*")
            lines.append("")
            
            lines.append("### 📝 摘要")
            lines.append("")
            summary = paper['summary'].replace('\n', ' ')
            lines.append(f"> {summary}")
            lines.append("")
            lines.append("---")
            lines.append("")
        
        lines.append(f"## ✅ 筛选完成")
        lines.append("")
        lines.append(f"*生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
        
        return "\n".join(lines)
    
    def generate_html_body(self, papers: List[Dict], daily_summary: str = "") -> str:
        """生成HTML格式邮件正文"""
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ArXiv cs.CV 每日论文精选</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            background: white;
            border-radius: 12px;
            padding: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #2c3e50;
            text-align: center;
            border-bottom: 3px solid #3498db;
            padding-bottom: 15px;
        }}
        .header-info {{
            text-align: center;
            color: #7f8c8d;
            margin-bottom: 30px;
        }}
        .header-info span {{
            margin: 0 15px;
        }}
        h2 {{
            color: #34495e;
            border-left: 4px solid #3498db;
            padding-left: 15px;
            margin-top: 30px;
        }}
        h3 {{
            color: #2c3e50;
            background: linear-gradient(135deg, #667eea 0%, #766ba6 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            padding: 10px 15px;
            border-radius: 8px;
        }}
        .score-card {{
            background: #f8f9fa;
            border-radius: 8px;
            padding: 15px;
            margin: 15px 0;
        }}
        .score-table {{
            width: 100%;
            border-collapse: collapse;
            margin: 10px 0;
        }}
        .score-table td {{
            padding: 10px;
            text-align: center;
            border: 1px solid #dee2e6;
        }}
        .score-table th {{
            background: #3498db;
            color: white;
            padding: 10px;
        }}
        .recommendation {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 12px 15px;
            margin: 10px 0;
            border-radius: 0 8px 8px 0;
        }}
        .abstract {{
            background: #e9ecef;
            border-radius: 8px;
            padding: 15px;
            margin: 15px 0;
            font-style: italic;
            color: #495057;
        }}
        .abstract::before {{
            content: "📝 ";
        }}
        .paper-meta {{
            color: #6c757d;
            font-size: 0.9em;
            margin: 10px 0;
        }}
        .paper-meta a {{
            color: #3498db;
            text-decoration: none;
        }}
        .paper-meta a:hover {{
            text-decoration: underline;
        }}
        .footer {{
            text-align: center;
            color: #adb5bd;
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #dee2e6;
        }}
        .tag {{
            display: inline-block;
            background: #3498db;
            color: white;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 0.85em;
            margin-right: 8px;
        }}
        .daily-summary {{
            background: #ffffff;
            color: #2c3e50;
            padding: 25px;
            border-radius: 8px;
            margin: 20px 0;
            min-height: 150px;
            border: 2px solid #8b9aff;
        }}
        .daily-summary h3 {{
            color: #2c3e50;
            margin: 0 0 15px 0;
            font-size: 20px;
            font-weight: bold;
            background: none;
            -webkit-background-clip: none;
            -webkit-text-fill-color: #2c3e50;
            padding: 0;
            border-radius: 0;
        }}
        .daily-summary p {{
            margin: 0;
            line-height: 1.8;
            font-size: 15px;
        }}
        .daily-summary p strong {{
            color: #2c3e50;
            font-weight: 600;
        }}
        .daily-summary p br {{
            display: block;
            content: "";
            margin: 5px 0;
        }}
        .translated-title {{
            background: #d1e7dd;
            color: #0f5132;
            padding: 8px 12px;
            border-radius: 6px;
            display: inline-block;
            margin: 10px 0;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📚 ArXiv cs.CV 每日论文精选</h1>
        <div class="header-info">
            <span>📅 {datetime.now().strftime('%Y年%m月%d日')}</span>
            <span>🎯 共{len(papers)}篇精选</span>
        </div>

        <h2>🎯 研究方向</h2>
        <div style="padding: 15px; background: #f8f9fa; border-radius: 8px;">
"""
        
        for i, area in enumerate(self.RESEARCH_AREAS, 1):
            html += f"""            <p style="margin: 8px 0;"><strong>{i}.</strong> {area}</p>
"""
        
        html += """        </div>
        
        <h2>📖 精选论文</h2>
"""
        
        if daily_summary:
            daily_summary_text = daily_summary.replace('\n', '<br>')
            daily_summary_text = daily_summary_text.replace('**', '<strong>')
            daily_summary_text = daily_summary_text.replace('**', '</strong>')
            html += f"""        <div class="daily-summary">
            <h3>📊 每日总结</h3>
            <p>{daily_summary_text}</p>
        </div>
        <hr style="border: none; border-top: 2px solid #dee2e6; margin: 25px 0;">
"""
        
        for i, paper in enumerate(papers, 1):
            html += f"""        <h3>【{i}】 {paper['title']}</h3>
        <div class="translated-title">🇨🇳 {paper.get('translated_title', '翻译中...')}</div>
        <div class="score-card">
            <table class="score-table">
                <tr>
                    <th>⭐ 综合评分</th>
                    <td><strong>{paper.get('overall_score', 'N/A')}/100</strong></td>
                </tr>
                <tr>
                    <td>相关性: {paper.get('relevance_score', 'N/A')}</td>
                    <td>创新性: {paper.get('innovation_score', 'N/A')}</td>
                    <td>学术价值: {paper.get('academic_score', 'N/A')}</td>
                </tr>
            </table>
        </div>
"""
            
            if paper.get('selection_reason'):
                html += f"""        <div class="recommendation">
            <strong>💡 推荐理由:</strong> {paper['selection_reason']}
        </div>
"""
            
            authors_str = ', '.join(paper['authors'][:5])
            if len(paper['authors']) > 5:
                authors_str += f', 等共{len(paper["authors"])}位作者'
            
            html += f"""        <div class="paper-meta">
            <span class="tag">🔗 ArXiv链接</span>
            <a href="{paper['arxiv_url']}" target="_blank">{paper['arxiv_url']}</a>
        </div>
        <div class="paper-meta">
            <span class="tag">👥 作者</span>
            {authors_str}
        </div>
        <div class="abstract">
            {paper['summary'].replace('<', '&lt;').replace('>', '&gt;')}
        </div>
        <hr style="border: none; border-top: 1px solid #dee2e6; margin: 25px 0;">
"""
        
        html += f"""        <div class="footer">
            <p>✨ 筛选完成 | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
    </div>
</body>
</html>
"""
        return html
    
    def send_email(self, markdown_content: str, html_content: str):
        """发送邮件"""
        print("正在发送邮件...")
        
        msg = MIMEMultipart('mixed')
        msg['From'] = self.sender_email
        msg['To'] = self.recipient_email
        msg['Subject'] = f"ArXiv cs.CV 每日论文精选 - {datetime.now().strftime('%Y年%m月%d日')}"
        
        msg_alternative = MIMEMultipart('alternative')
        msg.attach(msg_alternative)
        
        msg_html = MIMEText(html_content, 'html', 'utf-8')
        msg_alternative.attach(msg_html)
        
        part = MIMEBase('application', 'octet-stream')
        part.set_payload(markdown_content.encode('utf-8'))
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename="arxiv_papers_{datetime.now().strftime("%Y%m%d")}.md"')
        msg.attach(part)
        
        try:
            if self.smtp_port == 465:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
                server.starttls()
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            print(f"✅ 邮件发送成功至: {self.recipient_email}")
            return True
        except Exception as e:
            print(f"❌ 邮件发送失败: {e}")
            return False
    
    def generate_warning_html(self, error_message: str) -> str:
        """生成警告邮件的HTML内容"""
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>⚠️ ArXiv 论文筛选警告</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 700px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            background: white;
            border-radius: 12px;
            padding: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        .warning-banner {{
            background: linear-gradient(135deg, #ff6b6b 0%, #ee5a24 100%);
            color: white;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
            margin-bottom: 20px;
        }}
        .warning-banner h1 {{
            margin: 0;
            font-size: 24px;
        }}
        .warning-icon {{
            font-size: 48px;
            margin-bottom: 10px;
            display: block;
        }}
        .error-details {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 15px;
            margin: 20px 0;
            border-radius: 0 8px 8px 0;
        }}
        .error-details p {{
            margin: 8px 0;
            font-family: 'Courier New', monospace;
        }}
        .footer {{
            text-align: center;
            color: #adb5bd;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #dee2e6;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="warning-banner">
            <span class="warning-icon">⚠️</span>
            <h1>论文获取失败警告</h1>
        </div>

        <h2>📅 {datetime.now().strftime('%Y年%m月%d日')}</h2>
        <p><strong>状态:</strong> <span style="color: #dc3545;">❌ 失败</span></p>
        <p><strong>原因:</strong> 无法从 RSS 源获取论文列表</p>

        <div class="error-details">
            <p><strong>错误信息:</strong></p>
            <p>{error_message}</p>
        </div>

        <p><strong>可能的原因:</strong></p>
        <ul>
            <li>网络连接问题</li>
            <li>RSS源暂时不可用</li>
            <li>防火墙或代理设置问题</li>
        </ul>

        <p>请稍后重试，或检查网络配置。</p>

        <div class="footer">
            <p>⚠️ 警告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
    </div>
</body>
</html>
"""
        return html
    
    def send_warning_email(self, error_message: str):
        """发送警告邮件"""
        print("正在发送警告邮件...")
        
        html_content = self.generate_warning_html(error_message)
        
        msg = MIMEMultipart('mixed')
        msg['From'] = self.sender_email
        msg['To'] = self.recipient_email
        msg['Subject'] = f"⚠️ ArXiv 论文筛选失败 - {datetime.now().strftime('%Y年%m月%d日')}"
        
        msg.attach(MIMEText(html_content, 'html', 'utf-8'))
        
        try:
            if self.smtp_port == 465:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
                server.starttls()
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            print(f"✅ 警告邮件发送成功至: {self.recipient_email}")
            return True
        except Exception as e:
            print(f"❌ 警告邮件发送失败: {e}")
            return False
    
    def run(self) -> Tuple[str, str]:
        """
        执行完整的筛选流程
        
        Returns:
            (markdown_content, html_content) 元组
        """
        print("\n" + "=" * 80)
        print("🚀 开始执行 ArXiv 论文筛选任务")
        print("=" * 80 + "\n")
        
        papers, success = self.fetch_papers()
        
        if not success:
            error_msg = f"经过3次重试后仍无法从RSS源获取论文列表。\nRSS URL: {self.RSS_URL}\n时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            print(f"\n{error_msg}")
            
            self.send_warning_email(error_msg)
            
            if self.save_to_file:
                md_filename = f"arxiv_selected_papers_{datetime.now().strftime('%Y%m%d')}.md"
                md_filepath = os.path.join(os.path.dirname(__file__) or ".", md_filename)
                with open(md_filepath, 'w', encoding='utf-8') as f:
                    f.write("# ⚠️ ArXiv cs.CV 每日论文精选\n\n")
                    f.write(f"**📅 日期**: {datetime.now().strftime('%Y年%m月%d日')}\n\n")
                    f.write("## ❌ 获取失败\n\n")
                    f.write(f"**原因**: 无法从 RSS 源获取论文列表\n\n")
                    f.write(f"**时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                    f.write("---\n\n")
                    f.write("*此文件为空，因为无法获取论文列表。请检查网络连接或RSS源。*\n")
                print(f"\n💾 空文件已保存: {md_filepath}")
            
            return "", ""
        
        selected_papers = self.analyze_papers_with_llm(papers, self.top_k)
        
        selected_papers, daily_summary = self.translate_abstracts_to_chinese(selected_papers)
        
        selected_papers = self.translate_titles_to_chinese(selected_papers)
        
        markdown_content = self.generate_markdown(selected_papers, daily_summary)
        html_content = self.generate_html_body(selected_papers, daily_summary)
        
        if self.save_to_file:
            md_filename = f"arxiv_selected_papers_{datetime.now().strftime('%Y%m%d')}.md"
            md_filepath = os.path.join(os.path.dirname(__file__) or ".", md_filename)
            with open(md_filepath, 'w', encoding='utf-8') as f:
                f.write(markdown_content)
            print(f"\n💾 Markdown文件已保存: {md_filepath}")
        
        self.send_email(markdown_content, html_content)
        
        return markdown_content, html_content


def daily_job():
    """每日定时任务"""
    try:
        filter_tool = ArxivPaperFilter()
        filter_tool.run()
    except Exception as e:
        print(f"任务执行出错: {e}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='ArXiv 论文自动筛选工具')
    parser.add_argument('--config', type=str, default='config.yaml', help='配置文件路径')
    parser.add_argument('--run-now', action='store_true', help='立即执行一次')
    parser.add_argument('--schedule', action='store_true', help='启用定时任务（每天10:00）')
    
    args = parser.parse_args()
    
    if args.run_now:
        filter_tool = ArxivPaperFilter(config_path=args.config)
        filter_tool.run()
    
    elif args.schedule:
        print("⏰ 定时任务已启动，每天10:00自动执行")
        print("按 Ctrl+C 停止")
        
        schedule.every().day.at("10:00").do(daily_job)
        
        daily_job()
        
        while True:
            schedule.run_pending()
            time.sleep(60)
    
    else:
        filter_tool = ArxivPaperFilter(config_path=args.config)
        filter_tool.run()


if __name__ == "__main__":
    main()
