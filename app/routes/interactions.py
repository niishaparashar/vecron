from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, StrictBool
from app.database import get_db
from app.core.deps import get_current_user
from app.schemas import InteractionInSchema

router = APIRouter(prefix="/interactions", tags=["Interactions"])


class SavedState(BaseModel):
    saved: StrictBool


def _set_saved_state(user_id: int, opportunity_id: int, saved: bool) -> tuple[bool, bool]:
    """Serialize save/unsave for a user/job pair; return (saved, changed)."""
    conn = get_db()
    try:
        cursor = conn.cursor()
        # SERIAL primary keys fit the two-argument transaction advisory lock.
        # Concurrent requests for the same pair serialize without a migration.
        cursor.execute("SELECT pg_advisory_xact_lock(CAST(? AS integer), CAST(? AS integer))",
                       (user_id, opportunity_id))
        cursor.execute("SELECT opportunity_id FROM opportunities WHERE opportunity_id = ? FOR KEY SHARE",
                       (opportunity_id,))
        if cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        if saved:
            cursor.execute("""
                SELECT interaction_id FROM interactions
                WHERE user_id = ? AND opportunity_id = ? AND interaction_type = 'save'
                LIMIT 1
            """, (user_id, opportunity_id))
            changed = cursor.fetchone() is None
            if changed:
                cursor.execute("""
                    INSERT INTO interactions (
                        user_id, opportunity_id, interaction_type, interaction_weight, interacted_at
                    ) VALUES (?, ?, 'save', 3, ?)
                """, (user_id, opportunity_id, datetime.now().isoformat()))
        else:
            cursor.execute("""
                DELETE FROM interactions
                WHERE user_id = ? AND opportunity_id = ? AND interaction_type = 'save'
            """, (user_id, opportunity_id))
            changed = cursor.rowcount > 0
        conn.commit()
        return saved, changed
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@router.put("/saved/{opportunity_id}")
def set_saved_job(
    payload: SavedState,
    opportunity_id: int = Path(ge=1, le=2147483647),
    user_id: int = Depends(get_current_user),
):
    saved, _ = _set_saved_state(user_id, opportunity_id, payload.saved)
    return {"saved": saved}


@router.post("/interact")
def log_interaction(
    payload: InteractionInSchema,
    user_id: int = Depends(get_current_user),
):
    weight_map = {
        "view": 1,
        "save": 3,
        "apply": 5,
    }
    weight = weight_map.get(payload.interaction_type, 1)

    if payload.interaction_type == "save":
        if not 1 <= payload.opportunity_id <= 2147483647:
            raise HTTPException(status_code=422, detail="Invalid opportunity ID")
        saved, changed = _set_saved_state(user_id, payload.opportunity_id, True)
        return {"status": "interaction logged" if changed else "already saved", "saved": saved}

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO interactions(
            user_id,
            opportunity_id,
            interaction_type,
            interaction_weight,
            interacted_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            user_id,
            payload.opportunity_id,
            payload.interaction_type,
            weight,
            datetime.now().isoformat(),
        ),
    )

    conn.commit()
    conn.close()

    return {"status": "interaction logged", "saved": payload.interaction_type == "save"}


@router.get("/saved")
def get_saved_jobs(user_id: int = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            o.opportunity_id,
            o.company_name,
            o.title,
            o.experience_level,
            o.skills_required,
            o.location,
            o.workplace_type,
            o.apply_url,
            o.career_page_url,
            o.job_description,
            MAX(i.interacted_at) AS saved_at
        FROM interactions i
        JOIN opportunities o ON o.opportunity_id = i.opportunity_id
        WHERE i.user_id = ? AND i.interaction_type = 'save'
        GROUP BY
            o.opportunity_id, o.company_name, o.title, o.experience_level,
            o.skills_required, o.location, o.workplace_type, o.apply_url,
            o.career_page_url, o.job_description
        ORDER BY saved_at DESC
        """,
        (user_id,),
    )
    saved_jobs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {"saved_jobs": saved_jobs}
