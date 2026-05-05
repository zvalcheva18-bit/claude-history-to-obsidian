#!/usr/bin/env python3
"""
Extract business conversations from Claude.ai export and write
organized summaries to Obsidian vault.
"""

import json
import os
import re
from datetime import datetime
from collections import defaultdict

# ── Config ──────────────────────────────────────────────────────────
# Set these via environment variables or edit directly:
#   EXPORT_PATH: path to your Claude.ai conversations.json export
#   VAULT_DIR: path to your Obsidian vault output directory
EXPORT_PATH = os.environ.get("EXPORT_PATH", "./conversations.json")
VAULT_DIR = os.environ.get("VAULT_DIR", "./output/claude-history")

# ── Personal topics to EXCLUDE ──────────────────────────────────────
# Add regex patterns for conversation topics you want to skip.
# These are matched against conversation name + first human message.
PERSONAL_PATTERNS = [
    # Examples — customize for your own conversations:
    # r'health|fitness|gym',
    # r'gaming|matchup',
    # r'travel|itinerary',
    r'^greeting$|^greeting in',  # pure greetings with no substance
]
PERSONAL_RE = re.compile('|'.join(PERSONAL_PATTERNS), re.IGNORECASE)

# ── Category definitions ────────────────────────────────────────────
# Each category: (folder_name, display_name, keyword_patterns)
# Customize these categories and keyword patterns for your own conversations.
CATEGORIES = [
    ("01-branding-marketing", "Branding & Marketing", [
        r'brand', r'logo', r'instagram', r'linkedin', r'social media',
        r'content.*strat', r'marketing', r'carousel', r'\bad[s ]',
        r'advertising', r'reel', r'tiktok', r'video.*viral',
        r'motion graphics', r'branding', r'visual identity',
    ]),
    ("02-product", "Product", [
        r'product', r'feature', r'roadmap', r'module',
        r'landing page', r'infoproduct',
    ]),
    ("03-sales-strategy", "Sales & Strategy", [
        r'sales', r'funnel', r'outbound', r'cold call',
        r'prospecting', r'ICP', r'pricing', r'discovery',
        r'closing', r'improving sales',
    ]),
    ("04-clients-projects", "Client Projects", [
        # Add your own client name patterns here
        r'client project', r'deliverable',
    ]),
    ("05-contracts-legal", "Contracts & Legal", [
        r'contract', r'invoice', r'partnership',
        r'vesting', r'legal',
    ]),
    ("06-automation", "Automation & Workflows", [
        r'n8n', r'automat.*workflow', r'automat.*onboarding',
        r'webhook', r'workflow', r'zapier', r'make\.com',
    ]),
    ("07-operations-systems", "Operations & Systems", [
        r'\berp\b', r'\bcrm\b', r'roadmap',
        r'infrastructure', r'stack', r'migration',
    ]),
    ("08-ai-tools", "AI Tools & Agents", [
        r'AI agent', r'\bMCP\b', r'\bLLM\b',
        r'AI.*ecosystem', r'claude', r'GPT',
    ]),
    ("09-finance-admin", "Finance & Admin", [
        r'bank account', r'paypal', r'transfer',
        r'accounting', r'investment', r'finance',
        r'DNS', r'domain', r'google workspace',
    ]),
    ("10-team-leadership", "Team & Leadership", [
        r'\bteam\b', r'mentorship', r'hiring',
        r'\bCOO\b', r'account manager',
    ]),
    ("11-presentations", "Presentations & Docs", [
        r'presentation', r'webpage.*deploy',
        r'website.*deploy', r'pitch deck',
    ]),
]

# ── Helpers ──────────────────────────────────────────────────────────

def is_personal(name, first_human_text):
    """Return True if the conversation is personal / non-business."""
    combined = f"{name}\n{first_human_text}"
    return bool(PERSONAL_RE.search(combined))


def categorize(name, first_human_text):
    """Return (folder, display_name) for the conversation."""
    combined = f"{name}\n{first_human_text}"
    for folder, display, patterns in CATEGORIES:
        for pat in patterns:
            if re.search(pat, combined, re.IGNORECASE):
                return folder, display
    return "13-general-business", "General Business"


def extract_summary(conversation):
    """
    Extract a concise summary from a conversation:
    - Topic from title
    - Key questions asked (human messages)
    - Main conclusions/recommendations (assistant messages)
    """
    msgs = conversation.get('chat_messages', [])
    if not msgs:
        return ""

    human_msgs = [m['text'] for m in msgs if m.get('sender') == 'human' and m.get('text')]
    assistant_msgs = [m['text'] for m in msgs if m.get('sender') == 'assistant' and m.get('text')]

    parts = []

    # Key questions (first few human messages, condensed)
    if human_msgs:
        parts.append("## Key Questions & Requests\n")
        for i, msg in enumerate(human_msgs[:8]):
            # Truncate long messages
            text = msg.strip()
            if len(text) > 500:
                text = text[:500] + "..."
            parts.append(f"- {text}\n")

    # Extract conclusions from assistant messages
    # Focus on the last substantive assistant message (usually the conclusion)
    # and any message with structured content (bullets, headers)
    if assistant_msgs:
        parts.append("\n## Key Takeaways & Conclusions\n")

        # Strategy: get the last long assistant message as the "conclusion"
        # Also scan for bullet points and headers in all messages

        key_points = []

        for msg in assistant_msgs:
            # Extract bullet points
            for line in msg.split('\n'):
                line = line.strip()
                if line.startswith(('- **', '* **', '1. **', '2. **', '3. **', '4. **', '5. **', '6. **', '7. **', '8. **', '9. **')):
                    if len(line) > 20 and len(line) < 500:
                        key_points.append(line)
                # Extract headers as section markers
                elif line.startswith('## ') or line.startswith('### '):
                    key_points.append(f"\n**{line.lstrip('#').strip()}**")

        # Deduplicate while preserving order
        seen = set()
        unique_points = []
        for p in key_points:
            normalized = p.strip().lower()[:80]
            if normalized not in seen:
                seen.add(normalized)
                unique_points.append(p)

        # Limit to most important points
        if unique_points:
            for point in unique_points[:30]:
                parts.append(f"{point}\n")

        # Always include the last assistant message as "Final Response"
        last_msg = assistant_msgs[-1].strip()
        if len(last_msg) > 100:
            parts.append(f"\n## Final Response (Summary)\n")
            # Truncate if very long
            if len(last_msg) > 3000:
                last_msg = last_msg[:3000] + "\n\n*[...truncated]*"
            parts.append(last_msg + "\n")

    return '\n'.join(parts)


def slugify(text, max_len=60):
    """Convert text to a filename-safe slug."""
    text = text.strip()
    # Replace non-alphanumeric (including unicode letters) with hyphens
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_]+', '-', text)
    text = text.strip('-')
    if len(text) > max_len:
        text = text[:max_len].rsplit('-', 1)[0]
    return text or 'unnamed'


# ── Main ─────────────────────────────────────────────────────────────

def main():
    with open(EXPORT_PATH) as f:
        data = json.load(f)

    print(f"Loaded {len(data)} conversations")

    # Process conversations
    categorized = defaultdict(list)
    skipped = 0
    empty = 0

    for conv in data:
        msgs = conv.get('chat_messages', [])
        if not msgs:
            empty += 1
            continue

        name = (conv.get('name') or '').strip()
        date_str = conv.get('created_at', '')[:10]

        # Get first human message for classification
        first_human = ''
        for m in msgs:
            if m.get('sender') == 'human' and m.get('text'):
                first_human = m['text'][:300]
                break

        # Skip very short unnamed conversations
        if not name and len(msgs) <= 2:
            skipped += 1
            continue

        # Skip personal topics
        if is_personal(name, first_human):
            skipped += 1
            continue

        # Categorize
        folder, cat_display = categorize(name, first_human)

        # Build entry
        title = name or first_human[:80].replace('\n', ' ')
        summary = extract_summary(conv)

        categorized[folder].append({
            'title': title,
            'date': date_str,
            'msg_count': len(msgs),
            'category_display': cat_display,
            'summary': summary,
            'folder': folder,
        })

    # Write to vault
    os.makedirs(VAULT_DIR, exist_ok=True)
    total_written = 0

    for folder, convos in sorted(categorized.items()):
        folder_path = os.path.join(VAULT_DIR, folder)
        os.makedirs(folder_path, exist_ok=True)

        # Sort by date
        convos.sort(key=lambda x: x['date'])

        for conv in convos:
            slug = slugify(conv['title'])
            filename = f"{conv['date']}_{slug}.md"
            filepath = os.path.join(folder_path, filename)

            content = f"""---
title: "{conv['title'].replace('"', "'")}"
date: {conv['date']}
category: {conv['category_display']}
messages: {conv['msg_count']}
tags:
  - claude-history
  - {folder.split('-', 1)[1] if '-' in folder else folder}
---

# {conv['title']}

> **Date:** {conv['date']} | **Messages:** {conv['msg_count']} | **Category:** {conv['category_display']}

{conv['summary']}
"""
            with open(filepath, 'w') as f:
                f.write(content)
            total_written += 1

    # Write index file
    index_lines = [
        "---",
        "title: Claude Conversation History",
        "description: Business conversations from Claude.ai, organized by category",
        "---",
        "",
        "# Claude Conversation History",
        "",
        f"**Total conversations:** {total_written} | **Exported:** {datetime.now().strftime('%Y-%m-%d')}",
        "",
    ]

    for folder, convos in sorted(categorized.items()):
        display = convos[0]['category_display']
        index_lines.append(f"## {display} ({len(convos)})")
        index_lines.append("")
        for conv in sorted(convos, key=lambda x: x['date']):
            slug = slugify(conv['title'])
            filename = f"{conv['date']}_{slug}"
            link = f"{folder}/{filename}"
            index_lines.append(f"- [[{link}|{conv['date']} — {conv['title']}]]")
        index_lines.append("")

    with open(os.path.join(VAULT_DIR, "00-INDEX.md"), 'w') as f:
        f.write('\n'.join(index_lines))

    # Print summary
    print(f"\nDone!")
    print(f"  Written:  {total_written} conversation files")
    print(f"  Skipped:  {skipped} (personal/non-business)")
    print(f"  Empty:    {empty}")
    print(f"  Location: {VAULT_DIR}")
    print(f"\nCategories:")
    for folder, convos in sorted(categorized.items()):
        print(f"  {convos[0]['category_display']}: {len(convos)} files")


if __name__ == '__main__':
    main()
