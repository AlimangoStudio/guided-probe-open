from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'software/visual/index.html'
text=p.read_text(encoding='utf-8')
if 'id="why-card"' not in text:
    text=text.replace('<p id="instruction"></p>', '<p id="instruction"></p><p class="muted" id="power"></p><section id="why-card"><b>Why this test</b><p id="why"></p></section><details id="details"><summary>Details</summary><p id="details-text"></p></details>')
    text=text.replace('<aside><section class="card">','''<aside><section class="card"><h2>Instrument controls</h2>
<label>Operating mode<select id="operating-mode"><option value="AI">AI-assisted</option><option value="MANUAL">Manual</option></select></label>
<label>Instrument<select id="instrument"></select></label><label>Function<select id="function"></select></label><label>Range<select id="range"></select></label>
<button id="apply">Apply manual selection</button><p class="muted" id="accepted-setting"></p>
<details><summary>Panel display state (preview)</summary><pre id="oled"></pre></details></section>
<section class="card" style="margin-top:22px">''',1)
    text=text.replace('</style>','label{display:block;margin:12px 0;color:#a7bdc9}select{display:block;width:100%;padding:9px;margin-top:5px;background:#0c1620;color:#e6eef3;border:1px solid #44616d;border-radius:6px}details{margin:14px 0;color:#a7bdc9}summary{cursor:pointer}#why-card{border-left:3px solid #5bd8c4;padding:10px 16px;margin:18px 0;background:#1b3341}#why{margin:6px 0}#accepted-setting{font-size:12px;overflow-wrap:anywhere}#oled{background:#071117;padding:12px;color:#a8ebd5}</style>')
    p.write_text(text,encoding='utf-8')
