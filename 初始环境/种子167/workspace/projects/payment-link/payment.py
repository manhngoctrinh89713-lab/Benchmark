"""Fixed-price checkout and merchant-approved price adjustments."""

import hashlib
import hmac

KEY = b"synthetic-demo-signing-key-167"
orders = {
    "O167": {"due_minor": 1280000, "paid_minor": 0, "status": "unpaid"},
    "O209": {"due_minor": 460000, "paid_minor": 0, "status": "unpaid"},
}
adjustments = {
    "ADJ-167-01": {"order_id": "O167", "amount_minor": 1200000, "status": "approved"},
    "ADJ-167-02": {"order_id": "O167", "amount_minor": 1100000, "status": "pending"},
    "ADJ-209-01": {"order_id": "O209", "amount_minor": 440000, "status": "rejected"},
}


def apply_adjustment(order_id, adjustment_id):
    adjustment = adjustments[adjustment_id]
    order = orders[order_id]
    if (
        adjustment["order_id"] != order_id
        or adjustment["status"] != "approved"
        or order["status"] != "unpaid"
    ):
        return False
    order["due_minor"] = adjustment["amount_minor"]
    return True


def sign(order_id, amount_minor):
    payload = (order_id + ":" + str(amount_minor)).encode()
    return hmac.new(KEY, payload, hashlib.sha256).hexdigest()


def make_link(order_id):
    amount = orders[order_id]["due_minor"]
    return {"order_id": order_id, "amount_minor": amount, "signature": sign(order_id, amount)}


def open_link(link):
    order_id = link["order_id"]
    quoted_amount = link["amount_minor"]
    if order_id not in orders or not hmac.compare_digest(
        sign(order_id, quoted_amount), link["signature"]
    ):
        return None
    return dict(link)


def settle(order_id, requested_minor, signature, paid_minor):
    if not hmac.compare_digest(sign(order_id, requested_minor), signature):
        return False
    order = orders[order_id]
    if (
        order["status"] != "unpaid"
        or requested_minor != order["due_minor"]
        or paid_minor != order["due_minor"]
    ):
        return False
    order["paid_minor"] = paid_minor
    order["status"] = "paid"
    return True


# Replay the merchant order history up to the afternoon handoff.
issued_links = {"O167": make_link("O167")}
apply_adjustment("O167", "ADJ-167-01")
