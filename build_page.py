import markdown, datetime, re

recap = open("recap.md").read()
# Add a blank line before any bullet list so it renders properly
recap = re.sub(r"([^\n])\n(\* )", r"\1\n\n\2", recap)
body = markdown.markdown(recap)
updated = datetime.datetime.now().strftime("%B %d, %Y")

html = f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI NFL Weekly Recap</title>
<style>
 body {{ font-family: -apple-system, sans-serif; max-width: 720px;
        margin: 40px auto; padding: 0 20px; line-height: 1.6; color: #222; }}
 h1 {{ color: #013369; }} h3 {{ color: #D50A0A; }}
 .meta {{ color: #777; font-size: 14px; }}
</style></head><body>
<p class="meta">Updated {updated} · Data: nflverse · Written by AI, verified against SQL</p>
{body}
<hr><p class="meta">Built by Khizrali Kradiya · SQL + DuckDB + Gemini API</p>
</body></html>"""

open("index.html", "w").write(html)
print("Built index.html")
