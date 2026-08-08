from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Item, User
from app.rate_limit import limiter
from app.schemas import ItemCreate, ItemOut

settings = get_settings()
router = APIRouter(prefix="/items", tags=["items"])


@router.post("", response_model=ItemOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.rate_limit_authenticated)
def create_item(
    request: Request,
    response: Response,
    payload: ItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = Item(owner_id=current_user.id, name=payload.name, description=payload.description)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("", response_model=list[ItemOut])
@limiter.limit(settings.rate_limit_authenticated)
def list_items(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(Item).filter(Item.owner_id == current_user.id).all()


@router.get("/{item_id}", response_model=ItemOut)
@limiter.limit(settings.rate_limit_authenticated)
def get_item(
    request: Request,
    response: Response,
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_owned_item(db, item_id, current_user.id)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.rate_limit_authenticated)
def delete_item(
    request: Request,
    response: Response,
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_owned_item(db, item_id, current_user.id)
    db.delete(item)
    db.commit()


def _get_owned_item(db: Session, item_id: str, owner_id: str) -> Item:
    item = db.query(Item).filter(Item.id == item_id, Item.owner_id == owner_id).first()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    return item
