-- =====================================================================
-- PKG_BUDGET_GUARD - budget checks written in PL/SQL
--
-- Rule (all amounts are NUMBER(12,2), so comparisons are exact):
--   net spend   = expenses - refunds in the calendar month
--   BREACH      : net spend  >  budget                 (strictly above 100 %)
--   WARNING     : net spend >= 75 % of budget          (exactly 100 % is only a WARNING)
--   OK          : below 75 %
-- Only WARNING and BREACH months are stored in BUDGET_FLAG; a month that
-- returns to OK (for example after a refund) has its flag removed.
--
-- Error codes raised by VALIDATE_REFUND
--   -20010 refund has no purchase reference and is not flagged as orphan
--   -20011 invalid budget amount passed to STATUS_FOR
--   -20012 refund points at something that is not an EXPENSE
--   -20013 refund is dated before the purchase
--   -20014 refund category differs from the purchase category
--   -20015 total refunds for a purchase exceed the purchase amount
-- =====================================================================
CREATE OR REPLACE PACKAGE pkg_budget_guard AS
  c_warn_pct CONSTANT NUMBER := 75;

  FUNCTION status_for (p_net_spend IN NUMBER, p_budget IN NUMBER) RETURN VARCHAR2 DETERMINISTIC;
  FUNCTION net_spend_for (p_category_id IN NUMBER, p_month IN DATE) RETURN NUMBER;
  PROCEDURE check_budget (p_category_id IN NUMBER, p_month IN DATE);
  PROCEDURE check_all;
  PROCEDURE validate_refund (p_refund_id IN VARCHAR2);
END pkg_budget_guard;
/

CREATE OR REPLACE PACKAGE BODY pkg_budget_guard AS

  FUNCTION status_for (p_net_spend IN NUMBER, p_budget IN NUMBER) RETURN VARCHAR2 DETERMINISTIC IS
  BEGIN
    IF p_budget IS NULL OR p_budget <= 0 THEN
      RAISE_APPLICATION_ERROR(-20011, 'Budget must be a positive amount');
    END IF;
    IF p_net_spend > p_budget THEN
      RETURN 'BREACH';
    ELSIF p_net_spend * 100 >= c_warn_pct * p_budget THEN
      RETURN 'WARNING';
    END IF;
    RETURN 'OK';
  END status_for;

  -- half-open month filter: >= 1st of month AND < 1st of next month
  FUNCTION net_spend_for (p_category_id IN NUMBER, p_month IN DATE) RETURN NUMBER IS
    v_total NUMBER;
  BEGIN
    SELECT NVL(SUM(net_spend), 0)
      INTO v_total
      FROM fact_txn
     WHERE category_id = p_category_id
       AND txn_type IN ('EXPENSE', 'REFUND')
       AND txn_ts >= TRUNC(p_month, 'MM')
       AND txn_ts <  ADD_MONTHS(TRUNC(p_month, 'MM'), 1);
    RETURN v_total;
  END net_spend_for;

  PROCEDURE check_budget (p_category_id IN NUMBER, p_month IN DATE) IS
    v_month  DATE := TRUNC(p_month, 'MM');
    v_id     monthly_budget.budget_id%TYPE;
    v_budget monthly_budget.budget_amount%TYPE;
    v_cat    dim_category.category_name%TYPE;
    v_spent  NUMBER;
    v_status VARCHAR2(8);
    v_pct    NUMBER;
    v_msg    VARCHAR2(300);
  BEGIN
    BEGIN
      SELECT b.budget_id, b.budget_amount, c.category_name
        INTO v_id, v_budget, v_cat
        FROM monthly_budget b
        JOIN dim_category c ON c.category_id = b.category_id
       WHERE b.category_id = p_category_id AND b.budget_month = v_month;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RETURN;                                  -- no budget set for this category-month
    END;

    v_spent  := net_spend_for(p_category_id, v_month);
    v_status := status_for(v_spent, v_budget);
    v_pct    := ROUND(100 * v_spent / v_budget, 2);

    IF v_status = 'OK' THEN
      DELETE FROM budget_flag WHERE budget_id = v_id;
    ELSE
      v_msg := v_cat || ' ' || TO_CHAR(v_month, 'Mon YYYY') || ': net spend INR '
               || TO_CHAR(v_spent, 'FM999G990D00') || ' of INR ' || TO_CHAR(v_budget, 'FM999G990D00')
               || ' (' || TO_CHAR(v_pct, 'FM9990D00') || '%) - ' || v_status;
      MERGE INTO budget_flag f
      USING (SELECT v_id AS budget_id FROM dual) s
         ON (f.budget_id = s.budget_id)
       WHEN MATCHED THEN UPDATE
            SET f.net_spend = v_spent, f.utilisation_pct = v_pct, f.flag_level = v_status,
                f.flag_message = v_msg, f.flagged_at = SYSTIMESTAMP
       WHEN NOT MATCHED THEN INSERT (budget_id, net_spend, utilisation_pct, flag_level, flag_message)
            VALUES (v_id, v_spent, v_pct, v_status, v_msg);
    END IF;
  END check_budget;

  PROCEDURE check_all IS
  BEGIN
    FOR r IN (SELECT category_id, budget_month FROM monthly_budget ORDER BY budget_month, category_id) LOOP
      check_budget(r.category_id, r.budget_month);
    END LOOP;
  END check_all;

  PROCEDURE validate_refund (p_refund_id IN VARCHAR2) IS
    r_type   fact_txn.txn_type%TYPE;   r_amt  fact_txn.amount%TYPE;
    r_ts     fact_txn.txn_ts%TYPE;     r_cat  fact_txn.category_id%TYPE;
    r_ref    fact_txn.ref_txn_id%TYPE; r_orph fact_txn.is_orphan_refund%TYPE;
    p_type   fact_txn.txn_type%TYPE;   p_amt  fact_txn.amount%TYPE;
    p_ts     fact_txn.txn_ts%TYPE;     p_cat  fact_txn.category_id%TYPE;
    v_total  NUMBER;
  BEGIN
    SELECT txn_type, amount, txn_ts, category_id, ref_txn_id, is_orphan_refund
      INTO r_type, r_amt, r_ts, r_cat, r_ref, r_orph
      FROM fact_txn WHERE txn_id = p_refund_id;
    IF r_type <> 'REFUND' THEN
      RETURN;
    END IF;

    IF r_ref IS NULL THEN
      IF r_orph = 'Y' THEN
        RETURN;                                  -- orphan refund: purchase not in the data, allowed but flagged
      END IF;
      RAISE_APPLICATION_ERROR(-20010, 'Refund ' || p_refund_id || ' needs a purchase reference or must be flagged orphan');
    END IF;

    SELECT txn_type, amount, txn_ts, category_id
      INTO p_type, p_amt, p_ts, p_cat
      FROM fact_txn WHERE txn_id = r_ref;
    IF p_type <> 'EXPENSE' THEN
      RAISE_APPLICATION_ERROR(-20012, 'Refund ' || p_refund_id || ' must reverse an EXPENSE');
    END IF;
    IF r_ts < p_ts THEN
      RAISE_APPLICATION_ERROR(-20013, 'Refund ' || p_refund_id || ' is dated before its purchase');
    END IF;
    IF r_cat <> p_cat THEN
      RAISE_APPLICATION_ERROR(-20014, 'Refund ' || p_refund_id || ' category differs from the purchase');
    END IF;
    SELECT NVL(SUM(amount), 0) INTO v_total
      FROM fact_txn WHERE ref_txn_id = r_ref AND txn_type = 'REFUND';
    IF v_total > p_amt THEN
      RAISE_APPLICATION_ERROR(-20015, 'Refunds for ' || r_ref || ' (' || v_total || ') exceed the purchase (' || p_amt || ')');
    END IF;
  END validate_refund;

END pkg_budget_guard;
/
SHOW ERRORS
