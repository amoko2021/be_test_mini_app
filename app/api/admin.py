"""
Admin API routes.
Provides endpoints for admin operations (web dashboard).
"""

import logging
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from app.config import get_settings
from app.dependencies import get_pool
from app.jobs.xsmb_job import check_xsmb_result_job

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


class RunJobRequest(BaseModel):
    date: Optional[str] = None


def verify_admin_token(x_admin_token: str = Header(None)):
    """Verify admin token from header."""
    settings = get_settings()
    if not x_admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return True


@router.get("", response_class=HTMLResponse)
async def admin_page(request: Request, token: str = ""):
    """Serve the admin panel page."""
    settings = get_settings()
    
    if not token or token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    # Return simple admin page
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Admin Panel</title>
        <style>
            body {{ font-family: Arial; padding: 20px; max-width: 600px; margin: 0 auto; }}
            button {{ padding: 10px 20px; margin: 5px; cursor: pointer; }}
            .result {{ padding: 10px; margin: 10px 0; border-radius: 5px; }}
            .success {{ background: #d4edda; color: #155724; }}
            .error {{ background: #f8d7da; color: #721c24; }}
        </style>
    </head>
    <body>
        <h1>Admin Panel</h1>
        <h3>Run XSMB Job</h3>
        <input type="date" id="dateInput" value="{datetime.now().strftime('%Y-%m-%d')}">
        <button onclick="runJob()">Run Job</button>
        <div id="result"></div>
        
        <h3>Pending Withdrawals</h3>
        <button onclick="loadWithdraws()">Load</button>
        <div id="withdraws"></div>
        
        <script>
            const token = '{token}';
            
            async function runJob() {{
                const date = document.getElementById('dateInput').value;
                const res = await fetch('/admin/run-job', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json', 'X-Admin-Token': token }},
                    body: JSON.stringify({{ date }})
                }});
                const data = await res.json();
                document.getElementById('result').innerHTML = 
                    `<div class="result ${{res.ok ? 'success' : 'error'}}">${{data.message || data.error}}</div>`;
            }}
            
            async function loadWithdraws() {{
                const res = await fetch('/admin/withdraws/pending', {{
                    headers: {{ 'X-Admin-Token': token }}
                }});
                const data = await res.json();
                let html = '';
                for (const w of data.items || []) {{
                    html += `<div style="padding:10px;border:1px solid #ccc;margin:5px;">
                        #${{w.id}} | User: ${{w.user_id}} | Amount: ${{w.amount}} | Bank: ${{w.bank_info}}
                        <button onclick="approveWithdraw(${{w.id}})">Approve</button>
                        <button onclick="cancelWithdraw(${{w.id}})">Cancel</button>
                    </div>`;
                }}
                document.getElementById('withdraws').innerHTML = html || 'No pending withdrawals';
            }}
            
            async function approveWithdraw(id) {{
                await fetch(`/admin/withdraws/${{id}}/approved`, {{
                    method: 'POST',
                    headers: {{ 'X-Admin-Token': token }}
                }});
                loadWithdraws();
            }}
            
            async function cancelWithdraw(id) {{
                await fetch(`/admin/withdraws/${{id}}/canceled`, {{
                    method: 'POST',
                    headers: {{ 'X-Admin-Token': token }}
                }});
                loadWithdraws();
            }}
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html)


@router.post("/run-job")
async def run_xsmb_job(
    request: RunJobRequest,
    pool=Depends(get_pool),
    _=Depends(verify_admin_token),
):
    """Manually trigger the XSMB result checking job."""
    try:
        await check_xsmb_result_job(pool, target_date=request.date)
        return {"message": "Job executed successfully!"}
    except ValueError as e:
        error_msg = str(e)
        if "already been processed" in error_msg:
            raise HTTPException(status_code=409, detail=error_msg)
        raise HTTPException(status_code=400, detail=error_msg)
    except Exception as e:
        logger.error(f"Job execution failed: {e}")
        raise HTTPException(status_code=500, detail=f"Job failed: {str(e)}")


@router.get("/withdraws/pending")
async def get_pending_withdraws(
    pool=Depends(get_pool),
    _=Depends(verify_admin_token),
):
    """Get all pending withdrawal requests."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, user_id, amount, created_at, bank_info
            FROM withdraw_requests
            WHERE status = 'pending'
            ORDER BY created_at
            """
        )

    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "user_id": r["user_id"],
            "amount": float(r["amount"]),
            "created_at": r["created_at"].isoformat(),
            "bank_info": r["bank_info"] or "N/A",
        })

    return {"items": items}


@router.post("/withdraws/{withdraw_id}/approved")
async def approve_withdraw(
    withdraw_id: int,
    pool=Depends(get_pool),
    _=Depends(verify_admin_token),
):
    """Approve a pending withdrawal."""
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE withdraw_requests
            SET status = 'paid'
            WHERE id = $1 AND status = 'pending'
            """,
            withdraw_id,
        )
    
    if result.endswith("0"):
        raise HTTPException(status_code=404, detail="Withdrawal not found or already processed")
    
    return {"ok": True}


@router.post("/withdraws/{withdraw_id}/canceled")
async def cancel_withdraw(
    withdraw_id: int,
    pool=Depends(get_pool),
    _=Depends(verify_admin_token),
):
    """Cancel a pending withdrawal."""
    async with pool.acquire() as conn:
        result = await conn.execute(
            """
            UPDATE withdraw_requests
            SET status = 'canceled'
            WHERE id = $1 AND status = 'pending'
            """,
            withdraw_id,
        )
    
    if result.endswith("0"):
        raise HTTPException(status_code=404, detail="Withdrawal not found or already processed")
    
    return {"ok": True}


@router.post("/process-withdraws")
async def process_all_withdraws(
    pool=Depends(get_pool),
    _=Depends(verify_admin_token),
):
    """Process all pending withdrawals (mark as approved)."""
    async with pool.acquire() as conn:
        pending = await conn.fetch(
            "SELECT id, user_id, amount FROM withdraw_requests WHERE status = 'pending' ORDER BY created_at"
        )

        processed = []
        for row in pending:
            await conn.execute(
                "UPDATE withdraw_requests SET status = 'approved' WHERE id = $1",
                row["id"],
            )
            processed.append({
                "id": row["id"],
                "user_id": row["user_id"],
                "amount": float(row["amount"]),
            })

    return {"processed_count": len(processed), "processed": processed}
