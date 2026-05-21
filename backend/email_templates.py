"""Email HTML templates for StyleMate transactional emails.
All templates use inline CSS only.
"""
from typing import Dict, Any


def _base(inner: str) -> str:
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'></head>
<body style="margin:0;padding:0;background:#f8f8f7;font-family:'Outfit',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#0a0a0a;">
  <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:#f8f8f7;padding:40px 16px;">
    <tr><td align="center">
      <table role="presentation" cellpadding="0" cellspacing="0" width="600" style="background:#ffffff;max-width:600px;width:100%;">
        <tr><td style="padding:36px 40px 16px;border-bottom:1px solid #e5e5e5;">
          <div style="font-family:Georgia,'Times New Roman',serif;font-size:28px;letter-spacing:-0.5px;font-weight:600;">StyleMate</div>
          <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#888;margin-top:4px;">AI-enhanced fashion</div>
        </td></tr>
        <tr><td style="padding:36px 40px 40px;">{inner}</td></tr>
        <tr><td style="padding:20px 40px;border-top:1px solid #e5e5e5;font-size:11px;color:#888;letter-spacing:0.05em;">
          You are receiving this because you placed an order on StyleMate.
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


def _items_table(items: list) -> str:
    rows = ""
    for it in items:
        img = it.get("image") or ""
        rows += f"""<tr>
          <td style="padding:12px 0;border-bottom:1px solid #efefef;width:64px;">
            {'<img src="' + img + '" width="56" height="68" style="display:block;object-fit:cover;width:56px;height:68px;background:#f8f8f7;">' if img else ''}
          </td>
          <td style="padding:12px 12px;border-bottom:1px solid #efefef;font-size:14px;">
            <div style="font-weight:500;">{it.get('name','')}</div>
            <div style="color:#666;font-size:12px;margin-top:2px;">Size {it.get('size','')} · Qty {it.get('qty',1)}</div>
          </td>
          <td style="padding:12px 0;border-bottom:1px solid #efefef;text-align:right;font-family:'JetBrains Mono',monospace;font-variant-numeric:tabular-nums;font-size:14px;">
            ${(it.get('price', 0) * it.get('qty', 1)):.2f}
          </td>
        </tr>"""
    return f'<table role="presentation" cellpadding="0" cellspacing="0" width="100%">{rows}</table>'


def render_order_confirmation(order: Dict[str, Any], user: Dict[str, Any]) -> str:
    inner = f"""
      <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#555;margin-bottom:8px;">Order confirmed</div>
      <h1 style="font-family:Georgia,serif;font-weight:600;font-size:30px;line-height:1.2;margin:0 0 16px;">Thank you, {user.get('name','').split(' ')[0]}.</h1>
      <p style="font-size:15px;line-height:1.6;color:#555;margin:0 0 24px;">
        Your order <strong style="font-family:'JetBrains Mono',monospace;color:#0a0a0a;">#{order['id'][:8]}</strong>
        has been received. We'll send a shipping update as soon as it leaves our atelier.
      </p>
      <div style="border-top:1px solid #e5e5e5;padding-top:20px;margin-top:24px;">
        <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#555;margin-bottom:12px;">Pieces ({len(order['items'])})</div>
        {_items_table(order['items'])}
        <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin-top:16px;">
          <tr>
            <td style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#555;">Total</td>
            <td style="text-align:right;font-family:'JetBrains Mono',monospace;font-size:18px;font-weight:600;">${order['total']:.2f}</td>
          </tr>
        </table>
      </div>
      <div style="margin-top:32px;padding-top:24px;border-top:1px solid #e5e5e5;font-size:13px;color:#555;line-height:1.6;">
        <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#555;margin-bottom:8px;">Shipping to</div>
        <div style="color:#0a0a0a;">{order.get('full_name','')}</div>
        <div>{order.get('address','')}</div>
      </div>"""
    return _base(inner)


STATUS_COPY = {
    "confirmed": ("Order confirmed", "We've received your order and are preparing it for our team."),
    "processing": ("Order in production", "Your pieces are being prepared and packaged with care."),
    "shipped": ("Your order has shipped", "Your pieces are on their way. Expect them in a few business days."),
    "delivered": ("Order delivered", "Your StyleMate pieces have arrived. We hope you love them."),
    "cancelled": ("Order cancelled", "Your order has been cancelled. Any payments will be refunded shortly."),
}


def render_status_update(order: Dict[str, Any], user: Dict[str, Any]) -> str:
    title, body = STATUS_COPY.get(order["status"], ("Order updated", "Your order status has been updated."))
    inner = f"""
      <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#555;margin-bottom:8px;">{order['status']}</div>
      <h1 style="font-family:Georgia,serif;font-weight:600;font-size:30px;line-height:1.2;margin:0 0 16px;">{title}</h1>
      <p style="font-size:15px;line-height:1.6;color:#555;margin:0 0 28px;">
        Hi {user.get('name','').split(' ')[0]} — {body}
      </p>
      <div style="background:#f8f8f7;padding:18px 20px;font-size:13px;">
        <div style="font-size:11px;letter-spacing:2px;text-transform:uppercase;color:#555;margin-bottom:6px;">Order</div>
        <div style="font-family:'JetBrains Mono',monospace;font-size:14px;color:#0a0a0a;">#{order['id'][:8]}</div>
        <div style="font-family:'JetBrains Mono',monospace;font-size:14px;color:#0a0a0a;margin-top:6px;">${order['total']:.2f}</div>
      </div>"""
    return _base(inner)
