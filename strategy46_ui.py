"""Presentation-only consolidation; preserve legacy diagnostic DOM and scripts."""
BUILD='R1-build46-unified-dashboard'
def compose(html,panel):
    start='<section class="panel signal">'
    end='<section class="panel" id="historyReadinessPanel"'
    if html.count(start)!=1 or html.count(end)!=1 or html.count('</header>')!=1 or html.index(start)>=html.index(end):
        # Unknown layout: preserve all diagnostics rather than removing content.
        return html.replace('</body>',panel+'</body>',1)
    html=html.replace('UI v0.4.0-integrated5.2','UI Build 50 · legacy diagnostics retained',1)
    html=html.replace(start,'<details class="panel"><summary style="cursor:pointer;font-weight:bold">Advanced diagnostics · legacy signal panels (research only)</summary>'+start,1)
    html=html.replace(end,'</details>'+end,1)
    return html.replace('</header>','</header>'+panel,1)
