"""GST invoices and the finance export."""


def test_invoice_lists_lines_with_gst(client, customer, product, buy):
    """A customer's invoice shows each line with its GST rate and amount."""
    headers = customer()
    sku = product(price="250.00", category="Kitchen")
    order = buy(headers, {sku: 2}).get_json()
    invoice = client.get(f"/orders/{order['id']}/invoice", headers=headers).get_json()
    assert invoice["order_number"] == order["number"]
    assert invoice["lines"][0]["gst_rate"] == 12
    assert invoice["gst_total_paise"] == 50000 * 12 // 100


def test_invoice_for_missing_order_is_404(client, customer):
    """An order that doesn't exist has no invoice."""
    assert client.get("/orders/9999/invoice", headers=customer()).status_code == 404


def test_export_needs_admin(client, customer, admin_headers, product, buy):
    """Only admins can export invoices; the export lists paid orders since the date."""
    headers = customer()
    buy(headers, {product(): 1})
    assert client.get("/orders/invoices?since=2020-01-01", headers=headers).status_code == 403
    export = client.get("/orders/invoices?since=2020-01-01", headers=admin_headers).get_json()
    assert len(export["invoices"]) == 1


def test_export_rejects_bad_date(client, admin_headers):
    """'since' must be an ISO date."""
    response = client.get("/orders/invoices?since=yesterday", headers=admin_headers)
    assert response.status_code == 422
