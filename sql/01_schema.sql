-- =====================================================================
-- CampusPurse - Student Expense Tracker : Oracle schema (star schema)
-- Run order: 01_schema -> 02_load_data -> 03_views -> 04_pkg_budget_guard
--            -> 05_trigger -> 06_queries / 07_verify / 08_plsql_tests
-- Tested design target: Oracle 19c+ / 23ai / 26ai Free
-- =====================================================================
SET DEFINE OFF;

BEGIN
  FOR t IN (SELECT table_name FROM user_tables
            WHERE table_name IN ('BUDGET_FLAG','MONTHLY_BUDGET','FACT_TXN','DIM_CALENDAR',
                                 'DIM_WALLET','DIM_CATEGORY','DIM_PAY_MODE')) LOOP
    EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
  END LOOP;
END;
/

-- ---------------------------------------------------------------- dimensions
CREATE TABLE dim_calendar (
  date_key      NUMBER(8)     CONSTRAINT pk_dim_calendar PRIMARY KEY,   -- YYYYMMDD
  cal_date      DATE          NOT NULL CONSTRAINT uq_cal_date UNIQUE,
  day_name      VARCHAR2(10)  NOT NULL,
  day_of_week   NUMBER(1)     NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),   -- 1 = Monday
  is_weekend    CHAR(1)       NOT NULL CHECK (is_weekend IN ('Y','N')),
  week_start    DATE          NOT NULL,
  month_no      NUMBER(2)     NOT NULL,
  month_name    VARCHAR2(10)  NOT NULL,
  year_month    CHAR(7)       NOT NULL,                                 -- 2025-07
  month_start   DATE          NOT NULL,
  month_end     DATE          NOT NULL,
  quarter_no    NUMBER(1)     NOT NULL,
  academic_term VARCHAR2(20)  NOT NULL,
  is_month_end  CHAR(1)       NOT NULL CHECK (is_month_end IN ('Y','N'))
);

CREATE TABLE dim_wallet (
  wallet_id       NUMBER(2)     CONSTRAINT pk_dim_wallet PRIMARY KEY,
  wallet_name     VARCHAR2(30)  NOT NULL CONSTRAINT uq_wallet_name UNIQUE,
  wallet_type     VARCHAR2(10)  NOT NULL CHECK (wallet_type IN ('BANK','WALLET','CASH','PREPAID')),
  opening_balance NUMBER(12,2)  DEFAULT 0 NOT NULL
);

CREATE TABLE dim_category (
  category_id    NUMBER(3)     CONSTRAINT pk_dim_category PRIMARY KEY,
  category_name  VARCHAR2(40)  NOT NULL CONSTRAINT uq_category_name UNIQUE,
  category_group VARCHAR2(10)  NOT NULL CHECK (category_group IN ('INCOME','EXPENSE','TRANSFER')),
  is_budgeted    CHAR(1)       NOT NULL CHECK (is_budgeted IN ('Y','N'))
);

CREATE TABLE dim_pay_mode (
  mode_id   NUMBER(2)    CONSTRAINT pk_dim_pay_mode PRIMARY KEY,
  mode_name VARCHAR2(20) NOT NULL CONSTRAINT uq_mode_name UNIQUE
);

-- ---------------------------------------------------------------- fact
CREATE TABLE fact_txn (
  txn_id           VARCHAR2(12)  CONSTRAINT pk_fact_txn PRIMARY KEY,
  txn_ts           DATE          NOT NULL,                       -- date + time (to the second)
  date_key         NUMBER(8)     NOT NULL CONSTRAINT fk_txn_date     REFERENCES dim_calendar(date_key),
  wallet_id        NUMBER(2)     NOT NULL CONSTRAINT fk_txn_wallet   REFERENCES dim_wallet(wallet_id),
  category_id      NUMBER(3)     NOT NULL CONSTRAINT fk_txn_category REFERENCES dim_category(category_id),
  mode_id          NUMBER(2)     NOT NULL CONSTRAINT fk_txn_mode     REFERENCES dim_pay_mode(mode_id),
  txn_type         VARCHAR2(12)  NOT NULL
                   CONSTRAINT ck_txn_type CHECK (txn_type IN ('INCOME','EXPENSE','REFUND','TRANSFER_OUT','TRANSFER_IN')),
  direction        CHAR(2)       NOT NULL CONSTRAINT ck_direction CHECK (direction IN ('DR','CR')),
  amount           NUMBER(12,2)  NOT NULL CONSTRAINT ck_amount_pos CHECK (amount > 0),
  payee            VARCHAR2(80),
  note             VARCHAR2(200),
  category_source  VARCHAR2(12)  NOT NULL
                   CONSTRAINT ck_cat_source CHECK (category_source IN ('TAGGED','KEYWORD','REFUND_LINK','DEFAULT','SYSTEM')),
  ref_txn_id       VARCHAR2(12)  CONSTRAINT fk_txn_ref REFERENCES fact_txn(txn_id),   -- refund -> purchase
  transfer_ref     VARCHAR2(10),
  sign_fixed       CHAR(1)       DEFAULT 'N' NOT NULL CHECK (sign_fixed IN ('Y','N')),
  is_orphan_refund CHAR(1)       DEFAULT 'N' NOT NULL CHECK (is_orphan_refund IN ('Y','N')),
  -- virtual columns: net spend (+expense, -refund) and wallet balance effect
  net_spend NUMBER(12,2) GENERATED ALWAYS AS (
     CASE txn_type WHEN 'EXPENSE' THEN amount WHEN 'REFUND' THEN -amount ELSE 0 END) VIRTUAL,
  balance_effect NUMBER(12,2) GENERATED ALWAYS AS (
     CASE direction WHEN 'CR' THEN amount ELSE -amount END) VIRTUAL,
  -- debit/credit must agree with the transaction type
  CONSTRAINT ck_type_direction CHECK (
        (txn_type IN ('EXPENSE','TRANSFER_OUT')            AND direction = 'DR')
     OR (txn_type IN ('INCOME','REFUND','TRANSFER_IN')     AND direction = 'CR')),
  -- only refunds carry a reference or an orphan flag
  CONSTRAINT ck_ref_only_refund CHECK (ref_txn_id IS NULL OR txn_type = 'REFUND'),
  CONSTRAINT ck_orphan_only_refund CHECK (is_orphan_refund = 'N' OR txn_type = 'REFUND')
);


CREATE INDEX ix_txn_ts       ON fact_txn (txn_ts);
CREATE INDEX ix_txn_category ON fact_txn (category_id, txn_ts);
CREATE INDEX ix_txn_wallet   ON fact_txn (wallet_id);
CREATE INDEX ix_txn_ref      ON fact_txn (ref_txn_id);

-- ---------------------------------------------------------------- budgets
CREATE TABLE monthly_budget (
  budget_id     NUMBER GENERATED BY DEFAULT AS IDENTITY CONSTRAINT pk_monthly_budget PRIMARY KEY,
  category_id   NUMBER(3)    NOT NULL CONSTRAINT fk_budget_category REFERENCES dim_category(category_id),
  budget_month  DATE         NOT NULL CONSTRAINT ck_budget_month_first CHECK (budget_month = TRUNC(budget_month, 'MM')),
  budget_amount NUMBER(12,2) NOT NULL CONSTRAINT ck_budget_pos CHECK (budget_amount > 0),
  CONSTRAINT uq_budget_cat_month UNIQUE (category_id, budget_month)
);

-- rows written by the PL/SQL package: only WARNING and BREACH months appear here
CREATE TABLE budget_flag (
  flag_id         NUMBER GENERATED BY DEFAULT AS IDENTITY CONSTRAINT pk_budget_flag PRIMARY KEY,
  budget_id       NUMBER       NOT NULL CONSTRAINT fk_flag_budget REFERENCES monthly_budget(budget_id) ON DELETE CASCADE,
  net_spend       NUMBER(12,2) NOT NULL,
  utilisation_pct NUMBER(8,2)  NOT NULL,
  flag_level      VARCHAR2(8)  NOT NULL CONSTRAINT ck_flag_level CHECK (flag_level IN ('WARNING','BREACH')),
  flag_message    VARCHAR2(300),
  flagged_at      TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
  CONSTRAINT uq_flag_budget UNIQUE (budget_id)
);
