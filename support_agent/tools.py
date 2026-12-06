ORDERS = {
    "ORD-1001": {
        "product": "Laptop",
        "price": 1200.00,
        "days_since_delivery": 3,
        "status": "delivered",
    },
    "ORD-1002": {
        "product": "Monitor",
        "price": 350.00,
        "days_since_delivery": 45,
        "status": "delivered",
    },
}


def get_order(order_id: str) -> dict:
    """Retrieve customer order information.

    Args:
        order_id: The unique customer order ID.

    Returns:
        Order information or an error message.
    """

    print(f"Executing get_order: {order_id}")

    order = ORDERS.get(order_id)

    if order is None:
        return {
            "status": "error",
            "message": "Order not found",
        }

    return {
        "status": "success",
        "order_id": order_id,
        "order": order,
    }