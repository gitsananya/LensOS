import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.db.schema.asset import HybridSearchRequest
from app.db.schema.user import UserOutput
from app.service.assetService import AssetService
from app.utils.fileValidator import validate_file
from app.utils.protectRoute import get_current_user

logger = logging.getLogger(__name__)
assetRouter = APIRouter()


def run_asset_operation(operation, *args, **kwargs):
    try:
        return operation(*args, **kwargs)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Asset operation failed")
        raise HTTPException(status_code=500, detail="Asset operation failed.") from None


@assetRouter.post("/upload", status_code=201)
async def upload_asset(file: UploadFile, session: Session = Depends(get_db),
                       current_user: UserOutput = Depends(get_current_user)):
    await validate_file(file)
    asset = run_asset_operation(AssetService(session).upload_user_asset, current_user.id, file)
    return {"message": "Upload successful", "id": asset.id,
            "file_key": asset.file_key, "status": asset.status}


@assetRouter.get("")
def get_user_asset(session: Session = Depends(get_db),
                   current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).get_asset_for_user, current_user.id)


@assetRouter.get("/{asset_id}/status")
def get_asset_status(asset_id: int, session: Session = Depends(get_db),
                     current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).get_asset_status, current_user.id, asset_id)


@assetRouter.delete("/delete/{asset_id}")
def delete_user_asset(asset_id: int, session: Session = Depends(get_db),
                      current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).delete_asset, current_user.id, asset_id)


@assetRouter.post("/search")
def search_assets(query: str, session: Session = Depends(get_db),
                  current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).search_asset, current_user.id, query)


@assetRouter.post("/search/hybrid")
def hybrid_search_assets(search_request: HybridSearchRequest, session: Session = Depends(get_db),
                         current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).hybrid_search_assets, current_user.id, search_request)


@assetRouter.get("/filters")
def get_asset_filters(session: Session = Depends(get_db),
                      current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).get_asset_filters, current_user.id)


@assetRouter.get("/intelligence/{asset_id}")
def get_asset_intelligence(asset_id: int, session: Session = Depends(get_db),
                           current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).get_asset_intelligence, current_user.id, asset_id)


@assetRouter.patch("/reprocess/{asset_id}")
def reprocess_asset(asset_id: int, session: Session = Depends(get_db),
                    current_user: UserOutput = Depends(get_current_user)):
    return run_asset_operation(AssetService(session).reprocess_asset, current_user.id, asset_id)
