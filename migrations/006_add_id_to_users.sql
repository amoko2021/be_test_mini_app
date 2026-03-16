-- Add id column as primary key to users table
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_pkey;
ALTER TABLE users ADD COLUMN id SERIAL PRIMARY KEY;
ALTER TABLE users ADD CONSTRAINT users_user_id_key UNIQUE (user_id);
