-- Copies ejudge.mdl_run_comments (MyISAM, utf8) into pynformatics.run_comments (InnoDB, utf8mb4).
-- Safe to run again: it only adds rows whose id is not in the target yet. The source is not changed.
--
-- The old table holds HTML-escaped text; the new one holds it as typed.
--
-- The ejudge run_id and contest_id are not carried over. A comment without py_run_id gets it from
-- pynformatics.runs by those two ids; a comment that matches no run there is not copied.
--
--     mysql < migrations/migrate_run_comments.sql
--
-- Run it before deploying the code that uses the new table, and once more right after,
-- to pick up comments written to the old table in between.
SET NAMES utf8mb4;

-- AUTO_INCREMENT leaves a gap above the old ids (80796 on 2027-01-01), so a comment added to the
-- new table cannot take the id of one still waiting to be copied.
CREATE TABLE IF NOT EXISTS pynformatics.run_comments (
    `id`             INT NOT NULL AUTO_INCREMENT,
    `date`           DATETIME NOT NULL,
    `user_id`        INT NOT NULL,            -- author of the run
    `author_user_id` INT NOT NULL,            -- author of the comment
    `lines`          TEXT NOT NULL,
    `comment`        TEXT NOT NULL,
    `is_read`        TINYINT(1) NOT NULL DEFAULT 0,
    `py_run_id`      BIGINT UNSIGNED NOT NULL,  -- pynformatics.runs.id
    PRIMARY KEY (`id`),
    KEY `ix_run_comments_user` (`user_id`, `is_read`, `date`),
    KEY `ix_run_comments_author` (`author_user_id`),
    KEY `ix_run_comments_py_run_id` (`py_run_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 AUTO_INCREMENT=100000;

-- The comments to copy, each with its pynformatics run id (NULL: no such run).
CREATE OR REPLACE TEMPORARY TABLE pynformatics.run_comments_source AS
SELECT
    s.`id`, s.`date`, s.`user_id`, s.`author_user_id`, s.`is_read`,
    REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(s.`lines`, '&lt;', '<'), '&gt;', '>'), '&quot;', '"'), '&#x27;', ''''), '&#039;', ''''), '&amp;', '&') AS `lines`,
    REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(s.`comment`, '&lt;', '<'), '&gt;', '>'), '&quot;', '"'), '&#x27;', ''''), '&#039;', ''''), '&amp;', '&') AS `comment`,
    COALESCE(
        s.`py_run_id`,
        (SELECT MIN(r.`id`) FROM pynformatics.runs AS r
         WHERE r.`ej_run_id` = s.`run_id` AND r.`ej_contest_id` = s.`contest_id`)
    ) AS `py_run_id`
FROM ejudge.mdl_run_comments AS s;

INSERT INTO pynformatics.run_comments
    (`id`, `date`, `user_id`, `author_user_id`, `lines`, `comment`, `is_read`, `py_run_id`)
SELECT
    s.`id`, s.`date`, s.`user_id`, s.`author_user_id`, s.`lines`, s.`comment`, s.`is_read`, s.`py_run_id`
FROM pynformatics.run_comments_source AS s
WHERE s.`py_run_id` IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM pynformatics.run_comments AS t WHERE t.`id` = s.`id`);

-- Check: not_copied_or_different must be 0. dropped_without_run was 3 on 2027-01-01.
SELECT
    COUNT(*) AS source_rows,
    COALESCE(SUM(s.`py_run_id` IS NULL), 0) AS dropped_without_run,
    COALESCE(SUM(s.`py_run_id` IS NOT NULL AND NOT (
        t.`id` IS NOT NULL
        AND t.`date` <=> s.`date`
        AND t.`user_id` <=> s.`user_id`
        AND t.`author_user_id` <=> s.`author_user_id`
        AND BINARY t.`lines` <=> BINARY CONVERT(s.`lines` USING utf8mb4)
        AND BINARY t.`comment` <=> BINARY CONVERT(s.`comment` USING utf8mb4)
        AND t.`is_read` <=> s.`is_read`
        AND t.`py_run_id` <=> s.`py_run_id`
    )), 0) AS not_copied_or_different
FROM pynformatics.run_comments_source AS s
LEFT JOIN pynformatics.run_comments AS t ON t.`id` = s.`id`;

DROP TEMPORARY TABLE pynformatics.run_comments_source;
