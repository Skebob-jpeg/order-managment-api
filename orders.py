from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field

from database import get_order_or_404, get_session
from sqlalchemy import select
from models import OrderModel, OrderStatus

router = APIRouter()

logic = {
    OrderStatus.pending: [OrderStatus.processing, OrderStatus.cancelled],
    OrderStatus.processing: [OrderStatus.shipped, OrderStatus.cancelled],
    OrderStatus.shipped: [OrderStatus.delivered],
    OrderStatus.delivered: [],
    OrderStatus.cancelled: []
}

def validate_status_transition(new_status, current_status):
    if new_status not in logic[current_status]:
        raise HTTPException(status_code=400, detail="Bad request")

class Order(BaseModel):
    product: str = Field(min_length=2, max_length=200)
    quantity: int = Field(gt=0)

class ReplaceOrder(BaseModel):
    product: str = Field(min_length=2, max_length=200)
    quantity: int = Field(gt=0)
    status: OrderStatus

class UpdateOrder(BaseModel):
    product: str | None = Field(default=None, min_length=2, max_length=200)
    quantity: int | None = Field(default=None, gt=0)
    status: OrderStatus | None = Field(default=None)


class OrderResponse(BaseModel):
    id: int
    product: str
    quantity: int
    status: OrderStatus

    model_config = {"from_attributes" : True}


class DeletePatchPutOrder(BaseModel):
    message: str
    id: int


@router.post("", status_code=201, response_model=OrderResponse)
def create_order(order: Order, session=Depends(get_session)):
    new_order = OrderModel(product=order.product, quantity=order.quantity)
    session.add(new_order)
    session.commit()
    return new_order


@router.get("", response_model=list[OrderResponse])
def get_orders(
    min_quantity: int | None = Query(default=None, ge=0),
    product: str | None = Query(default=None, min_length=2, max_length=200),
    limit: int | None = Query(default=None, ge=1),
    offset: int | None = Query(default=None, ge=0),
    session=Depends(get_session),
):

    query = select(OrderModel)
    if min_quantity is not None:
        query = query.where(OrderModel.quantity >= min_quantity)
    if product is not None:
        query = query.where(OrderModel.product.like(f"%{product}%"))
    if limit is not None:
        query = query.limit(limit)
    if offset is not None:
        query = query.offset(offset)
    orders = session.execute(query).scalars().all()
    return orders


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, order = Depends(get_order_or_404)):
    return order


@router.put("/{order_id}", response_model=DeletePatchPutOrder)
def update_order(order_id: int, order: ReplaceOrder,
                 session=Depends(get_session),
                 existing_order = Depends(get_order_or_404)):
    validate_status_transition(order.status, existing_order.status)

    existing_order.product = order.product
    existing_order.quantity = order.quantity
    existing_order.status = order.status
    session.commit()

    return {"message": "Order updated", "id": order_id}


@router.delete("/{order_id}", response_model=DeletePatchPutOrder)
def delete_order(order_id: int, session = Depends(get_session), order = Depends(get_order_or_404)):
    session.delete(order)
    session.commit()
    return {"message": "Order deleted", "id": order_id}


@router.patch("/{order_id}", response_model=DeletePatchPutOrder)
def patch_order(order_id: int, order: UpdateOrder, session=Depends(get_session),
                existing_order = Depends(get_order_or_404)):

    order_data = order.model_dump(exclude_unset=True, exclude_none=True)
    if not order_data:
        raise HTTPException(status_code=400, detail="Bad request")

    if "status" in order_data:
        validate_status_transition(order_data["status"], existing_order.status)
    if "product" in order_data:
        existing_order.product = order_data["product"]
    if "quantity" in order_data:
        existing_order.quantity = order_data["quantity"]
    if "status" in order_data:
        existing_order.status = order_data["status"]
    session.commit()

    return {"message": "Order updated", "id": order_id}
