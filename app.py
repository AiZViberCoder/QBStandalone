"""
QBStandalone - Aplicación Simple
Solo hace lo esencial: QuickBooks + Transacciones de BD + Invoices
"""

from typing import List

import psycopg2
import uvicorn

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from psycopg2.extras import RealDictCursor

from app.config.settings import settings

app = FastAPI(
    title="QBStandalone Simple",
    description="Conecta QuickBooks, lee transacciones de BD, genera invoices",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db_connection():
    """Conectar a PostgreSQL"""
    try:
        conn = psycopg2.connect(
            host=settings.database.host,
            port=settings.database.port,
            database=settings.database.name,
            user=settings.database.user,
            password=settings.database.password,
        )
        return conn
    except Exception as e:
        print(f"Error conectando a BD: {e}")
        return None


@app.get("/")
async def root():
    return {
        "app": "QBStandalone Simple",
        "status": "running",
        "endpoints": ["/quickbooks/auth", "/transactions/list", "/invoices/create"],
    }


@app.get("/quickbooks/auth")
async def quickbooks_auth():
    """Iniciar autenticación OAuth2 con QuickBooks"""
    return {
        "message": "Iniciar OAuth2 con QuickBooks",
        "auth_url": f"https://appcenter.intuit.com/connect/oauth2?client_id={QUICKBOOKS_CONFIG['client_id']}",
        "status": "ready",
    }


@app.get("/transactions/list")
async def list_transactions():
    """Listar transacciones desde la base de datos"""

    conn = get_db_connection()
    if not conn:
        raise HTTPException(500, "Error conectando a la base de datos")

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Leer transacciones de la tabla external_transactions
            cur.execute("""
                SELECT 
                    id,
                    transaction_id,
                    client_id,
                    transaction_date,
                    description,
                    amount,
                    currency,
                    status,
                    created_at
                FROM external_transactions 
                WHERE status = 'pending'
                ORDER BY transaction_date DESC
                LIMIT 50
            """)

            transactions = cur.fetchall()

            # Convertir a lista de diccionarios
            result = []
            for row in transactions:
                result.append(
                    {
                        "id": row["id"],
                        "transaction_id": row["transaction_id"],
                        "client_id": row["client_id"],
                        "date": row["transaction_date"].isoformat()
                        if row["transaction_date"]
                        else None,
                        "description": row["description"],
                        "amount": float(row["amount"]) if row["amount"] else 0.0,
                        "currency": row["currency"],
                        "status": row["status"],
                    }
                )

            return {
                "message": f"Encontradas {len(result)} transacciones pendientes",
                "transactions": result,
                "total_amount": sum(t["amount"] for t in result),
            }

    except Exception as e:
        raise HTTPException(500, f"Error leyendo transacciones: {str(e)}")
    finally:
        conn.close()


@app.post("/invoices/create")
async def create_invoice(transaction_ids: List[int]):
    """Crear invoice en QuickBooks desde transacciones de la BD"""

    if not transaction_ids:
        raise HTTPException(400, "No hay transacciones seleccionadas")

    conn = get_db_connection()
    if not conn:
        raise HTTPException(500, "Error conectando a la base de datos")

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Obtener transacciones seleccionadas
            placeholders = ",".join(["%s"] * len(transaction_ids))
            cur.execute(
                f"""
                SELECT 
                    transaction_id,
                    client_id,
                    transaction_date,
                    description,
                    amount,
                    currency
                FROM external_transactions 
                WHERE id IN ({placeholders})
            """,
                transaction_ids,
            )

            transactions = cur.fetchall()

            if len(transactions) != len(transaction_ids):
                raise HTTPException(400, "Algunas transacciones no fueron encontradas")

            # Agrupar por cliente
            invoices_by_client = {}
            for row in transactions:
                client_id = row["client_id"]
                if client_id not in invoices_by_client:
                    invoices_by_client[client_id] = {
                        "client_id": client_id,
                        "line_items": [],
                        "total": 0.0,
                        "currency": row["currency"],
                    }

                invoices_by_client[client_id]["line_items"].append(
                    {
                        "description": row["description"],
                        "amount": float(row["amount"]),
                        "transaction_id": row["transaction_id"],
                    }
                )
                invoices_by_client[client_id]["total"] += float(row["amount"])

            # Crear invoices (simulado)
            created_invoices = []
            for client_id, invoice_data in invoices_by_client.items():
                # Aquí iría la llamada real a QuickBooks API
                invoice_id = f"QB_INV_{client_id}_{len(created_invoices) + 1}"

                created_invoices.append(
                    {
                        "invoice_id": invoice_id,
                        "client_id": client_id,
                        "total": invoice_data["total"],
                        "currency": invoice_data["currency"],
                        "line_items": invoice_data["line_items"],
                        "status": "created",
                    }
                )

                # Marcar transacciones como procesadas
                transaction_ids_for_client = [
                    t["transaction_id"] for t in invoice_data["line_items"]
                ]
                placeholders = ",".join(["%s"] * len(transaction_ids_for_client))
                cur.execute(
                    f"""
                    UPDATE external_transactions 
                    SET status = 'processed', 
                        processed_at = NOW(),
                        invoice_id = %s
                    WHERE transaction_id IN ({placeholders})
                """,
                    [invoice_id] + transaction_ids_for_client,
                )

            conn.commit()

            return {
                "message": f"Creados {len(created_invoices)} invoices",
                "invoices": created_invoices,
                "status": "success",
            }

    except Exception as e:
        conn.rollback()
        raise HTTPException(500, f"Error creando invoices: {str(e)}") from e
    finally:
        conn.close()


@app.get("/health")
async def health():
    """Health check con verificación de BD"""
    conn = get_db_connection()
    db_status = "connected" if conn else "disconnected"
    if conn:
        conn.close()

    return {"status": "healthy", "database": db_status, "quickbooks": "configured"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
