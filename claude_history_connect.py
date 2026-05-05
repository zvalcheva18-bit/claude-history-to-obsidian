#!/usr/bin/env python3
"""
Add cross-references and hub notes to the Claude history vault.
Creates connections between related conversations via shared entities.
"""

import os, re
from collections import defaultdict

VAULT_DIR = os.path.expanduser("~/Desktop/my-second-brain/claude-history")
HUBS_DIR = os.path.join(VAULT_DIR, "00-hubs")

# ── Entity definitions ──────────────────────────────────────────────
# (entity_name, patterns, hub_category)
# hub_category groups entities into hub notes

ENTITIES = {
    # ── Clients ──
    'Фаворит Мебели':       ([r'фаворит мебели', r'фаворит'], 'client'),
    'Белани':                ([r'белани'], 'client'),
    'Момчил':                ([r'момчил'], 'client'),
    'Зехира':                ([r'зехира', r'[Zz]ahira'], 'client'),
    'Emko Parket':           ([r'[Ee]mko'], 'client'),
    'Dragma':                ([r'[Dd]ragma', r'FBA Academy'], 'client'),
    'Nayra':                 ([r'[Nn]ayra'], 'client'),
    'Abel':                  ([r'\bAbel\b'], 'client'),
    'Hugo Casal':            ([r'[Hh]ugo [Cc]asal'], 'client'),
    'Araminda Consulting':   ([r'[Aa]raminda'], 'client'),
    'Casa Cabal':            ([r'[Cc]asa [Cc]a'], 'client'),
    'Детски кът':            ([r'детски кът', r'[Дд]етски [Кк]ът'], 'client'),
    'Rob Armour':            ([r'[Rr]ob [Aa]rmour'], 'client'),
    'Golden World':          ([r'[Gg]olden [Ww]orld'], 'client'),
    'Счетоводна къща':       ([r'счетоводна'], 'client'),
    'Козметична фирма':      ([r'козметичн'], 'client'),
    'Хотел Приморско':       ([r'хотел.*приморско', r'семеен хотел'], 'client'),
    'Dissin Plast':          ([r'[Dd]issin.*[Pp]last'], 'client'),
    'Luxury Design School':  ([r'[Ll]uxury [Dd]esign'], 'client'),
    'ceogrowth':             ([r'ceogrowth'], 'client'),

    # ── Tools & Platforms ──
    'n8n':                   ([r'\bn8n\b'], 'tool'),
    'CRM':                   ([r'\bCRM\b'], 'tool'),
    'ERP':                   ([r'\bERP\b'], 'tool'),
    'Notion':                ([r'\bNotion\b'], 'tool'),
    'GHL / GoHighLevel':     ([r'\bGHL\b', r'GoHighLevel', r'HighLevel'], 'tool'),
    'Calendly':              ([r'\bCalendly\b'], 'tool'),
    'Google Workspace':      ([r'Google Workspace', r'\bGmail\b'], 'tool'),
    'Higgsfield / KLING':    ([r'[Hh]iggsfield', r'\bKLING\b'], 'tool'),
    'ElevenLabs':            ([r'ElevenLabs'], 'tool'),
    'Abacus AI':             ([r'[Aa]bacus'], 'tool'),
    'Docusign / Docusa':     ([r'[Dd]ocu(sa|sign)'], 'tool'),
    'MCP':                   ([r'\bMCP\b'], 'tool'),
    'Canva':                 ([r'\bCanva\b'], 'tool'),
    'Slack':                 ([r'\bSlack\b'], 'tool'),

    # ── Business themes ──
    'BlackWolf Brand':       ([r'[Bb]lack\s*[Ww]olf'], 'theme'),
    'MINIMAL Product':       ([r'\bMINIMAL\b'], 'theme'),
    'EU Grants':             ([r'европроект', r'ИСУМ', r'бенефициент', r'дигитализаци.*програм', r'BG16RF', r'70%.*финансиране'], 'theme'),
    'Instagram':             ([r'\b[Ii]nstagram\b'], 'theme'),
    'LinkedIn':              ([r'\b[Ll]inked[Ii]n\b'], 'theme'),
    'Content Strategy':      ([r'content.*strat', r'estrategia.*contenido', r'carousel'], 'theme'),
    'Funnel & Ads':          ([r'funnel', r'ad.*campaign', r'advertising.*campaign'], 'theme'),
    'Outbound & Prospecting':([r'outbound', r'cold call', r'prospecting', r'\bICP\b'], 'theme'),
    'Contracts & Legal':     ([r'contrat', r'договор', r'contract'], 'theme'),
    'Invoicing':             ([r'factura', r'\binvoice\b', r'фактура'], 'theme'),
    'Branding & Identity':   ([r'branding', r'brand.*identity', r'visual identity'], 'theme'),
    'AI Characters':         ([r'AI character', r'avatar.*IA', r'AI avatar', r'avatar.*ventas'], 'theme'),
    'Partnership & Equity':  ([r'partnership', r'vesting', r'asociación.*estratégica'], 'theme'),
    'Bulgaria Market':       ([r'български.*пазар', r'Bulgarian market', r'Bulgaria.*digi'], 'theme'),
    'Discovery Calls':       ([r'discovery', r'дисковъри'], 'theme'),
    'Sales Skills':          ([r'sales skill', r'improving sales', r'недоверие.*продажб'], 'theme'),
    'Pricing':               ([r'pricing', r'precios.*psicolog'], 'theme'),
    'Video Production':      ([r'motion graphics', r'viral video', r'video.*produc'], 'theme'),
    'Startup Funding':       ([r'стартъп.*програм', r'програма.*стартъп', r'женски стартъп'], 'theme'),
    'Presentations':         ([r'презентаци', r'presentation'], 'theme'),
    'Onboarding Automation': ([r'onboarding'], 'theme'),
    'Архивиране':            ([r'архивир', r'archiv.*system'], 'theme'),
    'Landing Page':          ([r'landing page'], 'theme'),
    'DNS & Domains':         ([r'\bDNS\b', r'[Nn]amecheap', r'dominio'], 'theme'),
}


def get_wikilink(rel_path):
    """Convert rel path to Obsidian wikilink."""
    # Remove .md extension for wikilink
    link = rel_path.replace('.md', '')
    return link


def get_display_name(rel_path):
    """Extract a nice display name from filename."""
    fname = os.path.basename(rel_path).replace('.md', '')
    # Format: 2026-02-04_Title-Here -> 2026-02-04 — Title Here
    parts = fname.split('_', 1)
    if len(parts) == 2:
        date, title = parts
        title = title.replace('-', ' ')
        return f"{date} — {title}"
    return fname.replace('-', ' ')


def main():
    # ── Step 1: Collect all files ──
    all_files = {}
    for root, dirs, files in os.walk(VAULT_DIR):
        for fname in files:
            if fname.endswith('.md') and fname != '00-INDEX.md' and '00-hubs' not in root:
                abs_path = os.path.join(root, fname)
                rel = os.path.relpath(abs_path, VAULT_DIR)
                all_files[rel] = abs_path

    print(f"Scanning {len(all_files)} files...")

    # ── Step 2: Tag each file with entities ──
    file_entities = {}
    file_contents = {}
    for rel_path, abs_path in all_files.items():
        with open(abs_path) as f:
            content = f.read()
        file_contents[rel_path] = content

        found = set()
        for entity, (patterns, _) in ENTITIES.items():
            for pat in patterns:
                if re.search(pat, content):
                    found.add(entity)
                    break
        file_entities[rel_path] = found

    # ── Step 3: Build entity→files map (only entities in 2+ files) ──
    entity_files = defaultdict(list)
    for rel_path, entities in file_entities.items():
        for e in entities:
            entity_files[e].append(rel_path)

    # Filter to connection-worthy entities
    connection_entities = {e: files for e, files in entity_files.items() if len(files) >= 2}

    # ── Step 4: Compute related files for each file ──
    # Related = shares an entity, ranked by number of shared entities
    file_relations = {}
    for rel_path, entities in file_entities.items():
        related = defaultdict(set)  # other_file -> set of shared entities
        for e in entities:
            if e in connection_entities:
                for other in connection_entities[e]:
                    if other != rel_path:
                        related[other].add(e)
        file_relations[rel_path] = related

    # ── Step 5: Append "Related Conversations" to each file ──
    files_updated = 0
    for rel_path, abs_path in all_files.items():
        related = file_relations.get(rel_path, {})
        if not related:
            continue

        content = file_contents[rel_path]

        # Remove existing Related section if re-running
        content = re.sub(r'\n---\n\n## 🔗 Related Conversations\n.*', '', content, flags=re.DOTALL)

        # Sort by: number of shared entities (desc), then alphabetically
        ranked = sorted(related.items(), key=lambda x: (-len(x[1]), x[0]))

        # Build the section
        lines = ["\n---\n", "## Related Conversations\n"]

        # Group by shared entity count for clarity
        shown = 0
        max_shown = 15  # Don't overwhelm with links

        # First: strong connections (3+ shared entities)
        strong = [(f, ents) for f, ents in ranked if len(ents) >= 3]
        if strong:
            lines.append("**Strongly related:**")
            for other_file, shared_ents in strong[:8]:
                link = get_wikilink(other_file)
                display = get_display_name(other_file)
                tags = ", ".join(sorted(shared_ents)[:4])
                lines.append(f"- [[{link}|{display}]] — *{tags}*")
                shown += 1
            lines.append("")

        # Then: moderate connections (2 shared entities)
        moderate = [(f, ents) for f, ents in ranked if len(ents) == 2]
        if moderate and shown < max_shown:
            lines.append("**Also related:**")
            for other_file, shared_ents in moderate[:max_shown - shown]:
                link = get_wikilink(other_file)
                display = get_display_name(other_file)
                tags = ", ".join(sorted(shared_ents))
                lines.append(f"- [[{link}|{display}]] — *{tags}*")
                shown += 1
            lines.append("")

        # Light connections (1 shared entity) — just list a few
        light = [(f, ents) for f, ents in ranked if len(ents) == 1]
        if light and shown < max_shown:
            remaining = max_shown - shown
            if remaining > 0:
                lines.append("**See also:**")
                for other_file, shared_ents in light[:remaining]:
                    link = get_wikilink(other_file)
                    display = get_display_name(other_file)
                    lines.append(f"- [[{link}|{display}]]")
                if len(light) > remaining:
                    lines.append(f"- *...and {len(light) - remaining} more*")
                lines.append("")

        # Shared tags
        my_entities = file_entities[rel_path]
        entity_tags = [f"[[00-hubs/{e.replace('/', '-')}|{e}]]" for e in sorted(my_entities) if e in connection_entities]
        if entity_tags:
            lines.append(f"**Tags:** {' · '.join(entity_tags)}")
            lines.append("")

        new_content = content.rstrip() + '\n' + '\n'.join(lines)

        with open(abs_path, 'w') as f:
            f.write(new_content)
        files_updated += 1

    print(f"Updated {files_updated} files with cross-references")

    # ── Step 6: Create hub notes ──
    os.makedirs(HUBS_DIR, exist_ok=True)

    hub_categories = {
        'client': ('Clients', 'All client project conversations'),
        'tool': ('Tools & Platforms', 'Conversations involving specific tools'),
        'theme': ('Business Themes', 'Recurring business topics'),
    }

    hubs_created = 0
    for entity, (patterns, cat) in ENTITIES.items():
        files = entity_files.get(entity, [])
        if len(files) < 2:
            continue

        safe_name = entity.replace('/', '-')
        hub_path = os.path.join(HUBS_DIR, f"{safe_name}.md")
        cat_display, cat_desc = hub_categories.get(cat, ('Other', ''))

        # Sort files by date
        files_sorted = sorted(files, key=lambda x: os.path.basename(x))

        lines = [
            "---",
            f'title: "{entity}"',
            f"type: {cat}",
            f"category: {cat_display}",
            f"conversations: {len(files)}",
            "tags:",
            "  - hub",
            f"  - {cat}",
            "---",
            "",
            f"# {entity}",
            "",
            f"> **Type:** {cat_display} | **Conversations:** {len(files)}",
            "",
            "## Conversations",
            "",
        ]

        for fpath in files_sorted:
            link = get_wikilink(fpath)
            display = get_display_name(fpath)
            lines.append(f"- [[{link}|{display}]]")

        # Add related entities (entities that co-occur)
        related_entities = defaultdict(int)
        for fpath in files:
            for other_entity in file_entities.get(fpath, set()):
                if other_entity != entity:
                    related_entities[other_entity] += 1

        top_related = sorted(related_entities.items(), key=lambda x: -x[1])[:10]
        if top_related:
            lines.append("")
            lines.append("## Related Topics")
            lines.append("")
            for re_name, count in top_related:
                if count >= 2:
                    safe = re_name.replace('/', '-')
                    lines.append(f"- [[00-hubs/{safe}|{re_name}]] ({count} shared)")

        with open(hub_path, 'w') as f:
            f.write('\n'.join(lines) + '\n')
        hubs_created += 1

    # ── Step 7: Create master hub index ──
    master_lines = [
        "---",
        "title: Hub Index",
        "description: Map of Content — all entities connecting your Claude conversations",
        "---",
        "",
        "# Hub Index — Map of Content",
        "",
        "Navigate your Claude conversation history by entity.",
        "",
    ]

    for cat_key, (cat_display, cat_desc) in hub_categories.items():
        entities_in_cat = [(e, len(entity_files.get(e, []))) for e, (_, c) in ENTITIES.items() if c == cat_key and len(entity_files.get(e, [])) >= 2]
        entities_in_cat.sort(key=lambda x: -x[1])

        if entities_in_cat:
            master_lines.append(f"## {cat_display}")
            master_lines.append(f"*{cat_desc}*")
            master_lines.append("")
            for e_name, count in entities_in_cat:
                safe = e_name.replace('/', '-')
                master_lines.append(f"- [[00-hubs/{safe}|{e_name}]] — {count} conversations")
            master_lines.append("")

    with open(os.path.join(HUBS_DIR, "00-HUB-INDEX.md"), 'w') as f:
        f.write('\n'.join(master_lines))

    print(f"Created {hubs_created} hub notes + master index")
    print(f"\nDone! Open Obsidian → Graph View to see the connections.")


if __name__ == '__main__':
    main()
