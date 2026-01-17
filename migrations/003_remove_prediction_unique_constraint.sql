-- Remove global unique constraint to allow same number predictions on different days
-- App-level validation (prediction_exists) will check for duplicates within same day only

ALTER TABLE predictions 
DROP CONSTRAINT IF EXISTS predictions_user_id_category_number_key;
