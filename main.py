from fastapi import FastAPI

from orders import router

app = FastAPI()


@app.get("/about")
def get_about():
    return {"name": "Order Management API", "version": "1.0.0", "status": "running"}


app.include_router(router, prefix="/order")





