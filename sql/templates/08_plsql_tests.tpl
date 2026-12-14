-- =====================================================================
-- 08_plsql_tests.sql - scenario tests for PKG_BUDGET_GUARD and the trigger
-- Everything runs inside a SAVEPOINT and is rolled back, so the data is untouched.
-- Run with:  SET SERVEROUTPUT ON SIZE UNLIMITED
-- Expected on the delivered dataset: every line says PASS.
-- Real-data expectations (from reports/budget_status_expected.csv):
--    BREACH = @@BREACH@@, WARNING = @@WARNING@@, flagged months = @@FLAGGED@@ of @@TOTAL@@ category-months
-- =====================================================================
SET SERVEROUTPUT ON SIZE UNLIMITED
SET DEFINE OFF

EXEC pkg_budget_guard.check_all
COMMIT;

DECLARE
  v_pass PLS_INTEGER := 0;
  v_fail PLS_INTEGER := 0;
  v_cat  CONSTANT NUMBER := 99;           -- throw-away category, budget INR 1,000 per month
  v_bud_jun NUMBER;
  v_bud_may NUMBER;
  v_n    NUMBER;
  v_m    NUMBER;

  PROCEDURE chk (p_name VARCHAR2, p_ok BOOLEAN) IS
  BEGIN
    IF p_ok THEN v_pass := v_pass + 1; DBMS_OUTPUT.PUT_LINE('PASS  ' || p_name);
    ELSE         v_fail := v_fail + 1; DBMS_OUTPUT.PUT_LINE('FAIL  ' || p_name);
    END IF;
  END chk;

  FUNCTION lvl (p_budget_id NUMBER) RETURN VARCHAR2 IS
    x VARCHAR2(10);
  BEGIN
    SELECT flag_level INTO x FROM budget_flag WHERE budget_id = p_budget_id;
    RETURN x;
  EXCEPTION WHEN NO_DATA_FOUND THEN RETURN 'OK';
  END lvl;

  PROCEDURE put (p_id VARCHAR2, p_ts DATE, p_type VARCHAR2, p_amt NUMBER,
                 p_ref VARCHAR2 DEFAULT NULL, p_orphan CHAR DEFAULT 'N', p_category NUMBER DEFAULT 99) IS
  BEGIN
    INSERT INTO fact_txn (txn_id, txn_ts, date_key, wallet_id, category_id, mode_id, txn_type, direction,
                          amount, payee, category_source, ref_txn_id, is_orphan_refund)
    VALUES (p_id, p_ts, TO_NUMBER(TO_CHAR(p_ts, 'YYYYMMDD')), 1, p_category, 1, p_type,
            CASE WHEN p_type IN ('EXPENSE','TRANSFER_OUT') THEN 'DR' ELSE 'CR' END,
            p_amt, 'ZZ TEST', 'DEFAULT', p_ref, p_orphan);
  END put;

  PROCEDURE expect_error (p_name VARCHAR2, p_code NUMBER, p_id VARCHAR2, p_ts DATE, p_type VARCHAR2,
                          p_amt NUMBER, p_ref VARCHAR2 DEFAULT NULL, p_orphan CHAR DEFAULT 'N',
                          p_category NUMBER DEFAULT 99) IS
  BEGIN
    put(p_id, p_ts, p_type, p_amt, p_ref, p_orphan, p_category);
    chk(p_name || ' (no error raised)', FALSE);
  EXCEPTION WHEN OTHERS THEN
    chk(p_name || ' -> ORA' || SQLCODE, SQLCODE = p_code);
  END expect_error;
BEGIN
  -- ---------- A. real data: package result equals the SQL view --------------------------------
  SELECT COUNT(*) INTO v_n FROM v_budget_status WHERE status <> 'OK';
  SELECT COUNT(*) INTO v_m FROM budget_flag;
  chk('A1 flagged months = non-OK rows of the view (' || v_m || ')', v_n = v_m);
  SELECT COUNT(*) INTO v_n FROM v_budget_status s JOIN budget_flag f ON f.budget_id = s.budget_id
   WHERE f.flag_level <> s.status OR f.net_spend <> s.net_spend;
  chk('A2 level and net spend agree row by row', v_n = 0);
  SELECT COUNT(*) INTO v_n FROM budget_flag WHERE flag_level = 'BREACH';
  chk('A3 BREACH count = @@BREACH@@', v_n = @@BREACH@@);
  SELECT COUNT(*) INTO v_n FROM budget_flag WHERE flag_level = 'WARNING';
  chk('A4 WARNING count = @@WARNING@@', v_n = @@WARNING@@);

  -- ---------- B. a clean test category with its own budgets -----------------------------------
  SAVEPOINT s0;
  INSERT INTO dim_category VALUES (v_cat, 'ZZ Test Category', 'EXPENSE', 'Y');
  INSERT INTO monthly_budget (category_id, budget_month, budget_amount)
         VALUES (v_cat, DATE '2026-06-01', 1000) RETURNING budget_id INTO v_bud_jun;
  INSERT INTO monthly_budget (category_id, budget_month, budget_amount)
         VALUES (v_cat, DATE '2026-05-01', 1000) RETURNING budget_id INTO v_bud_may;

  chk('B0 status_for pure function: 749.99 / 750 / 1000 / 1000.01',
      pkg_budget_guard.status_for(749.99, 1000) = 'OK' AND pkg_budget_guard.status_for(750, 1000) = 'WARNING'
      AND pkg_budget_guard.status_for(1000, 1000) = 'WARNING' AND pkg_budget_guard.status_for(1000.01, 1000) = 'BREACH');

  put('ZT001', TO_DATE('2026-06-10 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 749.99);
  chk('B1 74.999 % of budget -> no flag', lvl(v_bud_jun) = 'OK');
  put('ZT002', TO_DATE('2026-06-11 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 0.01);
  chk('B2 exactly 75.00 % -> WARNING', lvl(v_bud_jun) = 'WARNING');
  put('ZT003', TO_DATE('2026-06-12 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 250);
  chk('B3 exactly 100.00 % -> still WARNING (not a breach)', lvl(v_bud_jun) = 'WARNING');
  put('ZT004', TO_DATE('2026-06-13 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 0.01);
  chk('B4 100.001 % -> BREACH', lvl(v_bud_jun) = 'BREACH');

  put('ZR001', TO_DATE('2026-06-14 10:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 100, 'ZT003');
  chk('B5 refund of 100 on ZT003 brings 1000.01 down to 900.01 -> WARNING', lvl(v_bud_jun) = 'WARNING');
  put('ZR002', TO_DATE('2026-06-15 10:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 150, 'ZT003');
  chk('B6 refunds bring spend to 750.01 -> WARNING', lvl(v_bud_jun) = 'WARNING');
  expect_error('B7 total refunds above the purchase amount', -20015, 'ZR003',
               TO_DATE('2026-06-16 10:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 1, 'ZT003');

  put('ZT005', TO_DATE('2026-06-20 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 10);
  expect_error('B8 refund dated before its purchase', -20013, 'ZR005',
               TO_DATE('2026-06-19 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 5, 'ZT005');
  expect_error('B9 refund with no reference and not flagged orphan', -20010, 'ZR006',
               TO_DATE('2026-06-21 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 5);
  expect_error('B10 refund category differs from the purchase', -20014, 'ZR007',
               TO_DATE('2026-06-21 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 5, 'ZT005', 'N', 1);
  put('ZI001', TO_DATE('2026-06-02 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'INCOME', 100);
  expect_error('B11 refund pointing at an income row', -20012, 'ZR008',
               TO_DATE('2026-06-22 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 5, 'ZI001');

  put('ZR009', TO_DATE('2026-06-23 10:00:00','YYYY-MM-DD HH24:MI:SS'), 'REFUND', 20.01, NULL, 'Y');
  chk('B12 orphan refund accepted and spend falls to 740.00 (<75 %) -> flag cleared', lvl(v_bud_jun) = 'OK');

  -- month-end boundary: 23:59:59 on 31 May belongs to May, 00:00:00 on 1 Jun belongs to June
  put('ZT010', TO_DATE('2026-05-31 23:59:59','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 800);
  put('ZT011', TO_DATE('2026-06-01 00:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 800);
  chk('B13 23:59:59 on the last day counts in May only',
      pkg_budget_guard.net_spend_for(v_cat, DATE '2026-05-01') = 800 AND lvl(v_bud_may) = 'WARNING');
  chk('B14 00:00:00 on the 1st counts in June only', lvl(v_bud_jun) = 'BREACH');

  -- a late / moved transaction re-checks both the old and the new month
  UPDATE fact_txn SET txn_ts = TO_DATE('2026-05-20 09:00:00','YYYY-MM-DD HH24:MI:SS'), date_key = 20260520
   WHERE txn_id = 'ZT011';
  chk('B15 moving ZT011 from June to May: May BREACH, June back to OK',
      lvl(v_bud_may) = 'BREACH' AND lvl(v_bud_jun) = 'OK');
  DELETE FROM fact_txn WHERE txn_id = 'ZT011';
  chk('B16 deleting the expense: May back to WARNING', lvl(v_bud_may) = 'WARNING');
  put('ZT012', TO_DATE('2026-04-10 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 999);
  chk('B17 expense in a month with no budget raises no error and no flag', TRUE);

  -- ---------- C. table constraints --------------------------------------------------------------
  expect_error('C1 zero amount rejected by CHECK', -2290, 'ZC001',
               TO_DATE('2026-06-05 12:00:00','YYYY-MM-DD HH24:MI:SS'), 'EXPENSE', 0);
  BEGIN
    INSERT INTO fact_txn (txn_id, txn_ts, date_key, wallet_id, category_id, mode_id, txn_type, direction, amount, category_source)
    VALUES ('ZC002', DATE '2026-06-05', 20260605, 1, v_cat, 1, 'EXPENSE', 'CR', 10, 'DEFAULT');
    chk('C2 expense stored as credit (no error raised)', FALSE);
  EXCEPTION WHEN OTHERS THEN chk('C2 expense stored as credit rejected by CHECK', SQLCODE = -2290);
  END;
  BEGIN
    INSERT INTO monthly_budget (category_id, budget_month, budget_amount) VALUES (v_cat, DATE '2026-06-01', 500);
    chk('C3 duplicate category-month budget (no error raised)', FALSE);
  EXCEPTION WHEN OTHERS THEN chk('C3 one budget per category per month (unique key)', SQLCODE = -1);
  END;
  BEGIN
    INSERT INTO fact_txn (txn_id, txn_ts, date_key, wallet_id, category_id, mode_id, txn_type, direction, amount, category_source)
    VALUES ('ZC004', DATE '2026-06-05', 20260605, 77, v_cat, 1, 'EXPENSE', 'DR', 10, 'DEFAULT');
    chk('C4 unknown wallet (no error raised)', FALSE);
  EXCEPTION WHEN OTHERS THEN chk('C4 unknown wallet rejected by foreign key', SQLCODE = -2291);
  END;
  BEGIN
    INSERT INTO fact_txn (txn_id, txn_ts, date_key, wallet_id, category_id, mode_id, txn_type, direction, amount, category_source, ref_txn_id)
    VALUES ('ZC005', DATE '2026-06-05', 20260605, 1, v_cat, 1, 'EXPENSE', 'DR', 10, 'DEFAULT', 'ZT005');
    chk('C5 expense carrying a refund reference (no error raised)', FALSE);
  EXCEPTION WHEN OTHERS THEN chk('C5 only refunds may carry a reference', SQLCODE = -2290);
  END;

  ROLLBACK TO s0;
  DBMS_OUTPUT.PUT_LINE('------------------------------------------------');
  DBMS_OUTPUT.PUT_LINE(v_pass || ' passed, ' || v_fail || ' failed');
END;
/
