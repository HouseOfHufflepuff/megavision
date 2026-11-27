"""POLYSCI is the MEGAVISION league sponsor. Every MegaBot mail uses this.

Images are https URLs on the live site. Never cid:, never file://, never
data: URIs, never googleusercontent, never fonts.googleapis.com.
Gmail rewrites cid: attachments (GW11 went out as cid:att0 and arrived
as cid:att0_<hash>, broken). Google Fonts and google.com/search links
are the "goes to Google first" failure. href must be the destination.

Jer 2026-11-10: league recap/preview -- CTA button yes, banner PNG no.
The header mark is logo-polysci.png, the wordmark tx_nrg_v6 uses.

2026-11-27 campaign: Instagram. Watch RUN, then follow @0xpolysci.
The X profile stays on owner mail. League mail drives Instagram.
"""
from pathlib import Path

POLYSCI_URL = "https://x.com/0xPOLYSCI"
INSTAGRAM_PROFILE = "https://www.instagram.com/0xpolysci/"
INSTAGRAM_RUN = "https://www.instagram.com/p/DgMSXtSBoUh/"
POLYSCI_TAGLINE = "POLYSCI finds and exploits dislocations in capital markets."
SITE = "https://houseofhufflepuff.github.io/megavision"
WORDMARK_URL = f"{SITE}/brand/logo-polysci.png"
# Local copy of the same file, for the site build. Not an email src.
WORDMARK_PATH = Path(__file__).resolve().parent / "brand" / "logo-polysci.png"
PINK = "#FF3EB5"
BLACK = "#000000"
PAPER = "#EFEEEE"
INK = "#0F0F0F"
MUTED = "#545464"
WHITE = "#FFFFFF"


def sponsor_cta():
    return (
        f"MEGAVISION, sponsored by POLYSCI. {POLYSCI_TAGLINE} "
        f"POLYSCI is on Instagram. Watch RUN, then follow. "
        f"{INSTAGRAM_RUN} {INSTAGRAM_PROFILE}"
    )


def owner_header():
    return "MEGAVISION by POLYSCI"


def https_img(src, width, alt):
    """An image tag only when src is a live https URL. Anything else is omitted."""
    if not (src or "").startswith("https://"):
        return ""
    return (
        f'<img src="{src}" width="{width}" alt="{alt}" '
        f'style="display:block;width:{width}px;max-width:100%;height:auto;border:0">'
    )


def wordmark_html(src=None, href=None):
    """Header wordmark as pink type on black. Gmail's draft API strips
    remote <img> tags (the hosted png disappeared from the GW12 draft),
    and cid: attachments arrive with the wrong content-id. Type cannot
    break. href is Instagram for the current campaign."""
    dest = href if (href or "").startswith("https://") else INSTAGRAM_PROFILE
    return (
        f'<tr><td bgcolor="{BLACK}" style="background:{BLACK};padding:22px 28px 16px">'
        f'<a href="{dest}" style="text-decoration:none;'
        f'font-family:Arial,Helvetica,sans-serif;font-size:36px;line-height:36px;'
        f'font-weight:700;letter-spacing:-1px;color:{PINK}">'
        f'<font color="{PINK}">polysci</font></a></td></tr>'
    )


def owner_header_html():
    return (
        f'<p style="margin:0 0 4px;font-family:Arial,Helvetica,sans-serif;'
        f'font-size:13px;letter-spacing:2px;font-weight:700;color:{INK}">'
        f'MEGAVISION by <a href="{POLYSCI_URL}" style="color:{PINK};text-decoration:none">POLYSCI</a></p>'
    )


def owner_link_line():
    return POLYSCI_URL


def owner_link_html():
    return (
        f'<p style="margin:16px 0 0;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:20px">'
        f'<a href="{POLYSCI_URL}" style="color:{PINK}">{POLYSCI_URL}</a></p>'
    )


def wrap_owner_html(plain_body):
    """Owner mail: header + preformatted body + a plain X link. No banner."""
    import html as html_lib
    body = plain_body
    for prefix in (owner_header() + "\n" + POLYSCI_URL + "\n\n",
                   owner_header() + "\n\n",
                   owner_header() + "\n"):
        if body.startswith(prefix):
            body = body[len(prefix):]
            break
    if body.endswith("\n" + POLYSCI_URL):
        body = body[: -len(POLYSCI_URL)].rstrip()
    return f'''<!doctype html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;background:{PAPER};font-family:Arial,Helvetica,sans-serif;color:{INK}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAPER}">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:600px;max-width:600px;background:#ffffff;border:1px solid #ddd">
<tr><td style="padding:28px">
{owner_header_html()}
{owner_link_html()}
<pre style="margin:18px 0 0;font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5;white-space:pre-wrap">{html_lib.escape(body)}</pre>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>
'''


def _button(href, label, bgcolor, color, border=None):
    """One email-safe button. href must already be the destination https URL."""
    if not (href or "").startswith("https://"):
        return ""
    border_css = f"border:1px solid {border};" if border else "border:0;"
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="display:inline-table">'
        f'<tr><td bgcolor="{bgcolor}" style="background-color:{bgcolor};{border_css}padding:14px 22px">'
        f'<a href="{href}" style="color:{color};font-family:Arial,Helvetica,sans-serif;'
        'font-size:13px;font-weight:700;letter-spacing:2px;text-transform:uppercase;'
        f'text-decoration:none"><font color="{color}">{label}</font></a>'
        '</td></tr></table>'
    )


def sponsor_cta_html(include_banner=False, banner_cid=None, banner_src=None):
    """League CTA: black RUN poster, Watch RUN then Follow. No cid, no Google.

    banner_cid is ignored. A cid or file src is never written. include_banner
    is ignored -- the lower PNG banner stays off.
    """
    watch = _button(INSTAGRAM_RUN, "Watch RUN", PINK, BLACK)
    follow = _button(INSTAGRAM_PROFILE, "Follow POLYSCI", BLACK, PINK, border=PINK)
    return (
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" '
        'style="margin:8px 0 0 0">'
        f'<tr><td bgcolor="{BLACK}" style="background:{BLACK};padding:28px 28px 24px;'
        'font-family:Arial,Helvetica,sans-serif">'
        f'<p style="margin:0 0 10px;font-size:11px;letter-spacing:3px;text-transform:uppercase;color:{PINK}">'
        'POLYSCI on Instagram</p>'
        f'<p style="margin:0 0 12px;font-size:42px;line-height:42px;font-weight:700;letter-spacing:6px;color:{PINK}">'
        'RUN</p>'
        f'<p style="margin:0 0 18px;font-size:15px;line-height:22px;color:{WHITE}">'
        'POLYSCI is bootstrapping Instagram. Watch RUN. Then follow.</p>'
        '<table role="presentation" cellpadding="0" cellspacing="0" border="0">'
        f'<tr><td style="padding:0 12px 0 0">{watch}</td>'
        f'<td style="padding:0">{follow}</td></tr></table>'
        f'<p style="margin:16px 0 0;font-size:12px;line-height:18px;color:{PINK}">'
        f'<a href="{INSTAGRAM_RUN}" style="color:{PINK};text-decoration:underline">{INSTAGRAM_RUN}</a><br>'
        f'<a href="{INSTAGRAM_PROFILE}" style="color:{PINK};text-decoration:underline">{INSTAGRAM_PROFILE}</a>'
        '</p>'
        '</td></tr></table>'
    )


# Back-compat names used by older roster mail.
def two_halves_cta_html():
    return sponsor_cta_html(include_banner=False)


def two_halves_cta_text():
    return sponsor_cta()


def ensure_two_halves_cta(html_body):
    if "0xPOLYSCI" in html_body or "polysci" in html_body.lower():
        return html_body
    marker = "-- MegaBot"
    cta = sponsor_cta_html(include_banner=False)
    return html_body.replace(marker, cta + marker, 1) if marker in html_body else html_body + cta
