from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from database import get_session
from models import OrderModel, OrderStatus, Roles, OrderHistory
from order_history import add_to_history
from users import verify_current_user

order_router = APIRouter()

logic = {
    OrderStatus.pending: [OrderStatus.processing, OrderStatus.cancelled],
    OrderStatus.processing: [OrderStatus.shipped, OrderStatus.cancelled],
    OrderStatus.shipped: [OrderStatus.delivered],
    OrderStatus.delivered: [],
    OrderStatus.cancelled: []
}

def get_order_or_404(order_id,  session= Depends(get_session),
                     user = Depends(verify_current_user)):
    order = session.get(OrderModel, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.user_id != user.id:
        detail = "Forbidden"
        if user.Role == Roles.admin or user.Role == Roles.owner:
            detail += ". Use /admin/order instead"
        raise HTTPException(status_code=403, detail=detail)
    return order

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


@order_router.post("", status_code=201, response_model=OrderResponse)
def create_order(order: Order, session=Depends(get_session),
                 user = Depends(verify_current_user)):
    new_order = OrderModel(product=order.product, quantity=order.quantity, user_id=user.id)
    session.add(new_order)
    session.commit()
    return new_order


@order_router.get("", response_model=list[OrderResponse])
def get_orders(
    min_quantity: int | None = Query(default=None, ge=0),
    product: str | None = Query(default=None, min_length=2, max_length=200),
    limit: int | None = Query(default=None, ge=1),
    offset: int | None = Query(default=None, ge=0),
    session=Depends(get_session),
    user = Depends(verify_current_user)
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
    query = query.where(OrderModel.user_id == user.id)
    orders = session.execute(query).scalars().all()
    return orders


@order_router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, order = Depends(get_order_or_404)):
    return order


@order_router.put("/{order_id}", response_model=DeletePatchPutOrder)
def update_order(order_id: int, order: ReplaceOrder,
                 session=Depends(get_session),
                 existing_order = Depends(get_order_or_404), user = Depends(verify_current_user)):
    validate_status_transition(order.status, existing_order.status)

    existing_order.product = order.product
    existing_order.quantity = order.quantity
    old_status = existing_order.status
    existing_order.status = order.status
    session.commit()
    add_to_history(OrderHistory(order_id=order_id, changed_by_id=user.id, old_status=old_status,
                                new_status=existing_order.status), session)

    return {"message": "Order updated", "id": order_id}


@order_router.delete("/{order_id}", response_model=DeletePatchPutOrder)
def delete_order(order_id: int, session = Depends(get_session), order = Depends(get_order_or_404)):
    session.delete(order)
    session.commit()
    return {"message": "Order deleted", "id": order_id}


@order_router.patch("/{order_id}", response_model=DeletePatchPutOrder)
def patch_order(order_id: int, order: UpdateOrder, session=Depends(get_session),
                existing_order = Depends(get_order_or_404), user = Depends(verify_current_user)):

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
        old_status = existing_order.status
        existing_order.status = order_data["status"]
        add_to_history(OrderHistory(order_id=order_id, changed_by_id=user.id, old_status=old_status,
                                    new_status=existing_order.status), session)
    session.commit()

    return {"message": "Order updated", "id": order_id}
