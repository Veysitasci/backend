ALTER TABLE "user" ALTER COLUMN api_key TYPE VARCHAR(80);

UPDATE "user"
SET api_key = 'fikir-' || api_key
WHERE api_key IS NOT NULL
  AND api_key NOT LIKE 'fikir-%';
