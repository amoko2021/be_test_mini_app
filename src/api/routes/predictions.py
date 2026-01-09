"""
Prediction routes: manage game predictions and guesses.
"""

import logging

from aiohttp import web

from src.core.exceptions import DuplicateGuessError, NotFoundError, ValidationError
from src.services.prediction_service import prediction_service
from src.services.referral_service import referral_service

logger = logging.getLogger(__name__)


async def create_prediction(request: web.Request) -> web.Response:
    """
    Create a new prediction/guess.

    POST /prediction
    {
        "user_id": 123,
        "guess_number": 42
    }

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "guess_number": 42,
            "guessed_at": "2024-01-15T10:00:00"
        }
    }
    """
    try:
        body = await request.json()
        user_id = int(body.get("user_id", request.get("user_id", 0)))
        guess_number = int(body.get("guess_number", -1))

        if not user_id or not (0 <= guess_number <= 99):
            raise ValidationError("Invalid user_id or guess_number (must be 0-99)")

        # Create prediction
        result = await prediction_service.create_prediction(user_id, guess_number)

        # Process referral reward if applicable
        try:
            await referral_service.process_reward(user_id)
        except Exception as e:
            logger.warning(f"Referral reward processing failed: {str(e)}")

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "guess_number": guess_number,
                    "guessed_at": result["guessed_at"].isoformat() if result["guessed_at"] else None,
                },
            },
            status=201,
        )

    except DuplicateGuessError as e:
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "DUPLICATE_GUESS",
            },
            status=409,
        )
    except ValidationError as e:
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid parameters",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error creating prediction: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to create prediction",
                "error_code": "PREDICTION_ERROR",
            },
            status=500,
        )


async def update_loto_guess(request: web.Request) -> web.Response:
    """
    Update loto guess for today's prediction.

    POST /prediction-loto
    {
        "user_id": 123,
        "guess_number_loto": 123
    }

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "guess_number_loto": 123
        }
    }
    """
    try:
        body = await request.json()
        user_id = int(body.get("user_id", request.get("user_id", 0)))
        guess_loto = int(body.get("guess_number_loto", -1))

        if not user_id or not (100 <= guess_loto <= 999):
            raise ValidationError("Invalid user_id or guess_number_loto (must be 100-999)")

        # Update loto guess
        result = await prediction_service.update_loto_guess(user_id, guess_loto)

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "guess_number_loto": guess_loto,
                },
            },
            status=200,
        )

    except NotFoundError as e:
        return web.json_response(
            {
                "ok": False,
                "error": "No prediction found for today",
                "error_code": "NOT_FOUND",
            },
            status=404,
        )
    except ValidationError as e:
        return web.json_response(
            {
                "ok": False,
                "error": str(e),
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid parameters",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error updating loto guess: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Failed to update loto guess",
                "error_code": "PREDICTION_ERROR",
            },
            status=500,
        )


async def get_user_predictions(request: web.Request) -> web.Response:
    """
    Get user's prediction history.

    GET /prediction/{userId}?limit=10&offset=0

    Returns:
    {
        "ok": true,
        "data": {
            "predictions": [
                {
                    "guess_number": 42,
                    "guess_number_loto": 123,
                    "guessed_at": "2024-01-15T10:00:00"
                }
            ],
            "total": 50
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))
        limit = int(request.query.get("limit", 10))
        offset = int(request.query.get("offset", 0))

        if not user_id:
            raise ValueError("Invalid user ID")

        # Get predictions from service
        predictions = await prediction_service.get_user_predictions(user_id, limit, offset)

        data = {
            "user_id": user_id,
            "predictions": [
                {
                    "guess_number": p["guess_number"],
                    "guess_number_loto": p.get("guess_number_loto"),
                    "guessed_at": p["guessed_at"].isoformat() if p["guessed_at"] else None,
                }
                for p in predictions
            ],
            "limit": limit,
            "offset": offset,
        }

        return web.json_response(
            {
                "ok": True,
                "data": data,
            },
            status=200,
        )

    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid parameters",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error getting predictions: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR",
            },
            status=500,
        )


async def get_today_prediction(request: web.Request) -> web.Response:
    """
    Get today's prediction for user.

    GET /prediction/today/{userId}

    Returns:
    {
        "ok": true,
        "data": {
            "user_id": 123,
            "guess_number": 42,
            "guess_number_loto": 123,
            "guessed_at": "2024-01-15T10:00:00"
        }
    }
    """
    try:
        user_id = int(request.match_info.get("userId", 0))

        if not user_id:
            raise ValueError("Invalid user ID")

        # Get today's prediction
        prediction = await prediction_service.get_today_prediction(user_id)

        if not prediction:
            return web.json_response(
                {
                    "ok": True,
                    "data": {
                        "user_id": user_id,
                        "guess_number": None,
                        "guess_number_loto": None,
                        "guessed_at": None,
                    },
                },
                status=200,
            )

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user_id": user_id,
                    "guess_number": prediction["guess_number"],
                    "guess_number_loto": prediction.get("guess_number_loto"),
                    "guessed_at": prediction["guessed_at"].isoformat() if prediction["guessed_at"] else None,
                },
            },
            status=200,
        )

    except ValueError:
        return web.json_response(
            {
                "ok": False,
                "error": "Invalid user ID",
                "error_code": "VALIDATION_ERROR",
            },
            status=400,
        )
    except Exception as e:
        logger.error(f"Error getting today's prediction: {str(e)}")
        return web.json_response(
            {
                "ok": False,
                "error": "Internal server error",
                "error_code": "INTERNAL_ERROR",
            },
            status=500,
        )
