-- Run as a GoogleSQL script in BigQuery. No permanent tables required.
CREATE TEMP TABLE cases AS
SELECT * FROM UNNEST([
  STRUCT('99' AS raw_qty, '100.00' AS raw_price, NUMERIC '9900' AS expected),
  ('100', '100.00', NUMERIC '9000'),
  ('101', '0.05', NUMERIC '4.54'),
  ('', '100', NULL),
  ('oops', '100', NULL),
  ('100', NULL, NULL),
  ('-1', '100', NULL)
]);

CREATE TEMP TABLE results AS
WITH typed AS (
  SELECT *, SAFE_CAST(raw_qty AS INT64) AS quantity,
    SAFE_CAST(raw_price AS NUMERIC) AS price
  FROM cases
), priced AS (
  SELECT *, ROUND(CASE WHEN quantity >= 100 THEN quantity * price * NUMERIC '0.10'
    ELSE NUMERIC '0' END, 2) AS discount
  FROM typed
)
SELECT *, IF(quantity >= 0 AND price >= 0,
  ROUND(quantity * price - discount, 2), NULL) AS actual
FROM priced;

ASSERT (SELECT COUNTIF(actual IS DISTINCT FROM expected) FROM results) = 0
  AS 'Pricing boundary or invalid input mismatch';
SELECT * FROM results;
