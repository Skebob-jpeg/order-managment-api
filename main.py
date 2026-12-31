from fastapi import FastAPI

from orders import order_router
from users import user_router
from admin import admin_router
from order_history import order_history_router

app = FastAPI()

@app.get("/about")
def get_about():
    return {"name": "Order Management API", "version": "1.0.0", "status": "running"}


app.include_router(order_router, prefix="/order")
app.include_router(user_router)
app.include_router(admin_router, prefix="/admin")
app.include_router(order_history_router, prefix="/history")



