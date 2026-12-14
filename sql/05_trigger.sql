-- =====================================================================
-- TRG_FACT_TXN_BUDGET - compound trigger on FACT_TXN
--   * collects every (category, month) touched by an INSERT / UPDATE / DELETE
--     of an EXPENSE or REFUND (old AND new values, so a late or moved
--     transaction re-checks both months)
--   * AFTER STATEMENT: validates new refunds, then re-checks each touched budget
-- A compound trigger is used because a row-level trigger may not query the
-- table it is changing (ORA-04091 mutating table); the AFTER STATEMENT
-- section can.
-- Create this trigger AFTER the bulk load (02_load_data.sql) and then run
--   EXEC pkg_budget_guard.check_all; COMMIT;
-- =====================================================================
CREATE OR REPLACE TRIGGER trg_fact_txn_budget
FOR INSERT OR UPDATE OR DELETE ON fact_txn
COMPOUND TRIGGER

  TYPE t_month_map IS TABLE OF DATE INDEX BY VARCHAR2(40);   -- 'category|YYYYMM' -> first of month
  TYPE t_id_list   IS TABLE OF VARCHAR2(12);
  g_touched t_month_map;
  g_refunds t_id_list := t_id_list();

  PROCEDURE remember (p_category_id NUMBER, p_ts DATE) IS
  BEGIN
    g_touched(p_category_id || '|' || TO_CHAR(p_ts, 'YYYYMM')) := TRUNC(p_ts, 'MM');
  END remember;

  AFTER EACH ROW IS
  BEGIN
    IF INSERTING OR UPDATING THEN
      IF :NEW.txn_type IN ('EXPENSE', 'REFUND') THEN
        remember(:NEW.category_id, :NEW.txn_ts);
      END IF;
      IF :NEW.txn_type = 'REFUND' THEN
        g_refunds.EXTEND;
        g_refunds(g_refunds.LAST) := :NEW.txn_id;
      END IF;
    END IF;
    IF UPDATING OR DELETING THEN
      IF :OLD.txn_type IN ('EXPENSE', 'REFUND') THEN
        remember(:OLD.category_id, :OLD.txn_ts);
      END IF;
    END IF;
  END AFTER EACH ROW;

  AFTER STATEMENT IS
    v_key VARCHAR2(40);
  BEGIN
    FOR i IN 1 .. g_refunds.COUNT LOOP
      pkg_budget_guard.validate_refund(g_refunds(i));     -- raises ORA-200xx and rolls the statement back
    END LOOP;
    v_key := g_touched.FIRST;
    WHILE v_key IS NOT NULL LOOP
      pkg_budget_guard.check_budget(TO_NUMBER(SUBSTR(v_key, 1, INSTR(v_key, '|') - 1)), g_touched(v_key));
      v_key := g_touched.NEXT(v_key);
    END LOOP;
  END AFTER STATEMENT;

END trg_fact_txn_budget;
/
SHOW ERRORS
