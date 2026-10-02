from fastapi import FastAPI, Depends, HTTPException
from supabase import Client
from app.database import get_db

app = FastAPI(title="SnowFlow Hello World")


@app.get("/")
def hello_world():
    return {
        "message": "Hello World from SnowFlow API!"
    }


@app.get("/db-test")
def test_database_connection(db: Client = Depends(get_db)):
    try:
        # 1. Fetch all customers
        customers_res = db.table("Customer").select("id, company_name, phone").execute()

        # 2. Fetch all locations with their associated customer name
        locations_res = db.table("Location").select("id, name, address, priority, Customer(company_name)").execute()

        # 3. Fetch active routes
        routes_res = db.table("Route").select("id, status, driver_id, total_duration_sec").eq("status", "ACTIVE").execute()

        return {
            "status": "connected",
            "counts": {
                "customers": len(customers_res.data),
                "locations": len(locations_res.data),
                "active_routes": len(routes_res.data)
            },
            "sample_customers": customers_res.data,
            "sample_locations": locations_res.data,
            "active_routes": routes_res.data
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")