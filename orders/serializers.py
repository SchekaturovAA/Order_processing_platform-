from rest_framework import serializers
from .models import Order, OrderItem, Product
from .tasks import reserve_stock_task

class OrderItemSerializer(serializers.ModelSerializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())

    class Meta:
        model = OrderItem
        fields = ['product', 'quantity', 'price_at_order']
        read_only_fields = ['price_at_order']  # цена проставится автоматически

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = ['id', 'status', 'total_amount', 'created_at', 'items']
        read_only_fields = ['id', 'status', 'total_amount', 'created_at']

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        # Статус PENDING вместо немедленного NEW с проверкой
        order = Order.objects.create(status=Order.Status.PENDING, total_amount=0)

        total = 0
        for item_data in items_data:
            product = item_data['product']
            quantity = item_data['quantity']
            order_item = OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price_at_order=product.price
            )
            total += order_item.price_at_order * quantity

        order.total_amount = total
        order.save()

        # Ставим задачу в Celery
        reserve_stock_task.delay(order.id)

        return order