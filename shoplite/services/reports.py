"""Admin sales and stock reports: SQL with bound parameters (:name); top products via the ORM."""

from collections import Counter
from datetime import datetime

from sqlalchemy import DateTime, bindparam, select, text

from shoplite import faults
from shoplite.extensions import db
from shoplite.models import Order, OrderItem
from shoplite.models.order import STATUS_PAID, STATUS_SHIPPED

SALES_SUMMARY_SQL = text("""
    SELECT COUNT(*)                         AS orders,
           COALESCE(SUM(total_paise), 0)    AS revenue_paise,
           COALESCE(SUM(discount_paise), 0) AS discounts_paise,
           COALESCE(AVG(total_paise), 0)    AS average_order_paise
    FROM orders
    WHERE status IN ('paid', 'shipped')
      AND created_at >= :start AND created_at < :end
""").bindparams(bindparam("start", type_=DateTime), bindparam("end", type_=DateTime))

LOW_STOCK_SQL = text("""
    SELECT p.sku, p.name, i.on_hand, i.reserved, i.on_hand - i.reserved AS sellable
    FROM inventory_items AS i
    JOIN products AS p ON p.id = i.product_id
    WHERE p.is_active = 1 AND i.on_hand - i.reserved <= :threshold
    ORDER BY sellable, p.sku
""")


def sales_summary(start: datetime, end: datetime) -> dict:
    """Orders, revenue, discounts and average order value between two dates."""
    faults.maybe_slow_query()
    row = db.session.execute(SALES_SUMMARY_SQL, {"start": start, "end": end}).mappings().one()
    return {"start": start.isoformat(), "end": end.isoformat(),
            **{key: int(value) for key, value in row.items()}}


def top_products(start: datetime, end: datetime, limit: int) -> list[dict]:
    """Best-selling products by units between two dates.

    Written with the ORM instead of raw SQL so it reads like the rest of the services and
    works with the models directly.
    """
    faults.maybe_slow_query()
    items = db.session.scalars(
        select(OrderItem).join(Order)
        .where(Order.status.in_((STATUS_PAID, STATUS_SHIPPED)),
               Order.created_at >= start, Order.created_at < end)
    ).all()
    units, revenue = Counter(), Counter()
    for item in items:
        units[item.product] += item.quantity
        revenue[item.product] += item.quantity * item.unit_price_paise
    ranked = sorted(units, key=lambda product: (-units[product], product.sku))
    return [{"sku": product.sku, "name": product.name, "units_sold": units[product],
             "revenue_paise": revenue[product]} for product in ranked[:limit]]


def low_stock(threshold: int) -> list[dict]:
    """Active products with sellable stock at or below the threshold."""
    faults.maybe_slow_query()
    return [dict(row) for row in db.session.execute(LOW_STOCK_SQL, {"threshold": threshold})
            .mappings()]
