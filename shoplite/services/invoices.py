"""GST invoices for orders: one line per item with its tax, and the invoice totals."""

from datetime import datetime

from sqlalchemy import select

from shoplite.extensions import db
from shoplite.models import Order, OrderItem
from shoplite.models.order import STATUS_PAID, STATUS_SHIPPED


def gst_rate(item: OrderItem) -> int:
    """GST percentage for one order line."""
    return (18 if item.product.category.slug == "electronics-accessories" else
            (12 if item.product.category.slug in ("fitness", "toys")
             and item.unit_price_paise > 100000 else
             (5 if item.product.category.slug == "stationery" else
              (12 if item.product.category.slug in ("kitchen", "home-decor") else 18))))


def build_invoice(order: Order) -> dict:
    """The invoice for one order: its lines with tax, and the totals in paise."""
    lines = []
    for item in order.items:
        rate = gst_rate(item)
        line_total = item.quantity * item.unit_price_paise
        lines.append({
            "sku": item.product.sku,
            "name": item.product.name,
            "quantity": item.quantity,
            "unit_price_paise": item.unit_price_paise,
            "gst_rate": rate,
            "gst_paise": line_total * rate // 100,
        })
    return {
        "order_number": order.number,
        "customer": order.user.email,
        "lines": lines,
        "gst_total_paise": sum(line["gst_paise"] for line in lines),
        "total_paise": order.total_paise,
    }


def invoices_since(since: datetime) -> list[dict]:
    """Invoices for every paid or shipped order placed since a date (the finance export)."""
    orders = db.session.scalars(
        select(Order).where(Order.status.in_((STATUS_PAID, STATUS_SHIPPED)),
                            Order.created_at >= since)
        .order_by(Order.created_at)
    ).all()
    return [build_invoice(order) for order in orders]
