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
EXPORT_PATH = "/Users/Zlatismac/Downloads/data-a1f1e5b1-5824-4aad-8d60-2e94b0a191bb-1776343042-a15a72ce-batch-0000/conversations.json"
VAULT_DIR = os.path.expanduser("~/Desktop/my-second-brain/claude-history")

# ── Personal topics to EXCLUDE ──────────────────────────────────────
PERSONAL_PATTERNS = [
    # Health / fitness
    r'lip sore|infection|ernia|gym|entrenamiento|ganar cinco kilos',
    # Gaming
    r'caitlyn|matchup|bronze|challenger|campeones para llegar',
    # Travel
    r'itinerario.*sofia|itinerario.*plovdiv',
    # Esoteric / personal
    r'supernatural|hidden powers|sentidos tiene el ser humano|senses and perception',
    # Hardware hobby
    r'construir tu primer móvil|hardware para construir',
    # Pure greetings (no substance)
    r'^greeting$|^greeting in|^vale$|^greeting king',
    # Generic / non-business
    r'compound interest|explicación de un tema|bolos con ernia',
    # Claude setup (meta, not business content)
    r'claude code auth|cambiar modelo de claude|opening claude in the terminal',
    r'conectar claude code|agregar client_id',
    r'introduction to sql',
]
PERSONAL_RE = re.compile('|'.join(PERSONAL_PATTERNS), re.IGNORECASE)

# ── Category definitions ────────────────────────────────────────────
# Each category: (folder_name, display_name, keyword_patterns)
CATEGORIES = [
    ("01-branding-marketing", "Branding & Marketing", [
        r'brand', r'logo', r'instagram', r'linkedin', r'social media',
        r'content.*strat', r'marketing', r'carousel', r'\bad[s ]',
        r'advertising', r'reel', r'tiktok', r'video.*viral', r'viral',
        r'scraper', r'perfil', r'posicionamiento', r'bio de instagram',
        r'avatar', r'contenido.*detallado', r'endorsement', r'higgsfield',
        r'motion graphics', r'branding', r'visual identity', r'UTM',
        r'unlearning.*marketing', r'social media.*team',
    ]),
    ("02-product-minimal", "Product & MINIMAL", [
        r'minimal', r'product bible', r'módulo', r'infoproduct',
        r'blackwolf.*landing', r'blackwolf.*design', r'blackwolf.*presentation',
        r'interinfinito', r'blackwolf.*track record', r'biblia de blackwolf',
        r'quién es blackwolf', r'blackwolf.*file org', r'landing page',
    ]),
    ("03-sales-strategy", "Sales & Strategy", [
        r'sales', r'ventas', r'funnel', r'outbound', r'cold call',
        r'prospecting', r'ICP', r'pricing', r'precios', r'discovery',
        r'дисковъри', r'продажб', r'недоверие', r'closing', r'monetización',
        r'lanzamiento', r'improving sales', r'bot de discovery',
        r'shifting.*market', r'english market', r'bulgarian market',
    ]),
    ("04-clients-projects", "Client Projects", [
        r'фаворит', r'белани', r'момчил', r'ивама', r'зехира',
        r'emko', r'dragma', r'hugo casal', r'nayra', r'abel',
        r'araminda', r'casa ca', r'детски кът', r'счетоводна',
        r'козметичн', r'хотел.*приморско', r'парке', r'уебсайт фирма',
        r'ceogrowth', r'golden world', r'luxury design',
    ]),
    ("05-contracts-legal", "Contracts & Legal", [
        r'contrat', r'contract', r'factura', r'invoice', r'comisión',
        r'vesting', r'partnership', r'colaboración', r'asociación',
        r'договор', r'подпис', r'дилема.*договор', r'спиране.*договор',
        r'документи.*подпис', r'firma', r'docusa',
    ]),
    ("06-eu-grants", "EU Grants & Digitalization (Bulgaria)", [
        r'европ', r'фондове', r'финансиране', r'дигитализац',
        r'ИСУМ', r'бенефициент', r'програма.*стартъп', r'грант',
        r'субсид', r'kit digital', r'70%.*финансиране',
        r'женски стартъп', r'предложение.*дигитализ',
        r'киберсигурност.*дигитализ', r'облачен проект.*европ',
        r'приоритетни фирми',
    ]),
    ("07-automation-n8n", "Automation & n8n", [
        r'n8n', r'automat.*workflow', r'automat.*onboarding',
        r'webhook', r'workflow', r'automat.*ventas',
        r'automat.*formularios',
    ]),
    ("08-operations-systems", "Operations & Systems", [
        r'\berp\b', r'\bcrm\b', r'система', r'roadmap',
        r'infraestructura', r'stack', r'migración', r'archiv',
        r'информационна', r'виртуално архивир',
    ]),
    ("09-ai-tools", "AI Tools & Agents", [
        r'AI agent', r'agente.*IA', r'\bMCP\b', r'\bLLM\b',
        r'abacus', r'AI решения', r'HUMINT', r'IA para',
        r'AI.*ecosystem', r'understanding MCP', r'ejecutar LLM',
    ]),
    ("10-finance-admin", "Finance & Admin", [
        r'cuenta bancaria', r'mercury', r'paypal', r'transferencia',
        r'\bEIN\b', r'contabilidad', r'inversión', r'financier',
        r'\bDNS\b', r'dominio', r'google workspace', r'gmail',
        r'calendly', r'suscripción', r'BBVA', r'namecheap',
    ]),
    ("11-team-leadership", "Team & Leadership", [
        r'\bteam\b', r'equipo', r'mentorship', r'mentor(?!ia)',
        r'\bCOO\b', r'account manager', r'AI specialist.*profesor',
        r'plan de estudios',
    ]),
    ("12-presentations", "Presentations & Docs", [
        r'презентац', r'presentation', r'webpage.*deploy',
        r'website.*deploy', r'vertex', r'оферта(?!.*búlgaro)',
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
