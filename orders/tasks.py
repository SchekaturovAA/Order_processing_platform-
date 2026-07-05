import time
from celery import shared_task
from django.db import transaction
from .models import Order, OrderItem, Product

@shared_task
def reserve_stock_task(order_id):
    try:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(id=order_id)
            # Идемпотентность: обрабатываем только PENDING
            if order.status != Order.Status.PENDING:
                return f"Order {order_id} already processed, status: {order.status}"

            items = order.items.select_related('product').all()
            insufficient = []
            for item in items:
                if item.product.stock < item.quantity:
                    insufficient.append(item.product.name)

            if insufficient:
                order.status = Order.Status.CANCELLED
                order.save()
                return f"Order {order_id} cancelled: insufficient stock for {', '.join(insufficient)}"

            # Списываем товары
            for item in items:
                product = item.product
                product.stock -= item.quantity
                product.save()

            order.status = Order.Status.RESERVED
            order.save()
            return f"Order {order_id} reserved successfully"
    except Order.DoesNotExist:
        return f"Order {order_id} not found"