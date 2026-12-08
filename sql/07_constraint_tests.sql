-- =====================================================================
-- 07_constraint_tests.sql  —  Ad-hoc test data for integrity constraints.
-- Each statement is executed inside its own sub-transaction and always
-- rolled back, so the database is never modified.
-- Result column: PASS if the outcome matches the expectation.
-- =====================================================================
\pset pager off

CREATE OR REPLACE FUNCTION pg_temp.try_stmt(stmt text, expect_reject boolean)
RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    BEGIN
        EXECUTE stmt;
        RAISE EXCEPTION USING ERRCODE = 'ZZ001', MESSAGE = 'accepted';  -- force rollback
    EXCEPTION
        WHEN SQLSTATE 'ZZ001' THEN
            RETURN CASE WHEN expect_reject THEN 'FAIL (accepted)' ELSE 'PASS (accepted)' END;
        WHEN OTHERS THEN
            RETURN CASE WHEN expect_reject THEN 'PASS' ELSE 'FAIL' END
                   || ' (rejected: ' || SQLERRM || ')';
    END;
END $$;

SELECT l.test_label AS test, pg_temp.try_stmt(t.stmt, t.expect_reject) AS result
FROM (VALUES
 ( 1, 'CHECK rating > 10',              true,
      $q$INSERT INTO rating VALUES ('tt0111161', 10.5, 5)$q$),
 ( 2, 'CHECK negative votes',           true,
      $q$UPDATE rating SET num_votes = -1 WHERE tconst = 'tt0111161'$q$),
 ( 3, 'FK rating for missing title',    true,
      $q$INSERT INTO rating VALUES ('tt00000000', 7.0, 100)$q$),
 ( 4, 'CHECK unknown title_type',       true,
      $q$INSERT INTO title (tconst, title_type, primary_title) VALUES ('tt99999910','podcast','X')$q$),
 ( 5, 'NOT NULL primary_title',         true,
      $q$INSERT INTO title (tconst, title_type, primary_title) VALUES ('tt99999911','movie',NULL)$q$),
 ( 6, 'PRIMARY KEY duplicate title',    true,
      $q$INSERT INTO title (tconst, title_type, primary_title) VALUES ('tt0111161','movie','Copy')$q$),
 ( 7, 'UNIQUE duplicate genre name',    true,
      $q$INSERT INTO genre (name) VALUES ('Drama')$q$),
 ( 8, 'CHECK end_year < start_year',    true,
      $q$INSERT INTO title (tconst, title_type, primary_title, start_year, end_year) VALUES ('tt99999912','tvSeries','X',2020,2010)$q$),
 ( 9, 'CHECK death before birth',       true,
      $q$INSERT INTO person VALUES ('nm99999901','Test Person',1990,1980)$q$),
 (10, 'CHECK episode is own parent',    true,
      $q$INSERT INTO episode VALUES ('tt0111161','tt0111161',1,1)$q$),
 (11, 'CHECK unknown principal category', true,
      $q$INSERT INTO title_principal VALUES ('tt0111161', 99, (SELECT nconst FROM person LIMIT 1), 'catering', NULL, NULL)$q$),
 (12, 'FK principal for missing person', true,
      $q$INSERT INTO title_principal VALUES ('tt0111161', 99, 'nm00000000', 'actor', NULL, NULL)$q$),
 (13, 'CHECK runtime must be positive', true,
      $q$INSERT INTO title (tconst, title_type, primary_title, runtime_minutes) VALUES ('tt99999913','movie','X',0)$q$),
 (14, 'valid new movie (should work)',  false,
      $q$INSERT INTO title (tconst, title_type, primary_title, start_year, runtime_minutes) VALUES ('tt99999914','movie','Valid Movie',2025,95)$q$),
 (15, 'valid new person (should work)', false,
      $q$INSERT INTO person VALUES ('nm99999902','Valid Person',1980,NULL)$q$),
 (16, 'ON DELETE CASCADE title->rating (should work)', false,
      $q$DELETE FROM title WHERE tconst = 'tt0111161'$q$)
) AS t(test, label, expect_reject, stmt)
CROSS JOIN LATERAL (SELECT test || '. ' || label) AS l(test_label)
ORDER BY t.test;
