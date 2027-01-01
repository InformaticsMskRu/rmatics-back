-- Copies ejudge.mdl_run_comments (MyISAM, utf8) into pynformatics.run_comments (InnoDB, utf8mb4).
-- Safe to run again: it only adds rows whose id is not in the target yet. The source is not changed.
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
    `run_id`         INT NOT NULL DEFAULT 0,  -- ejudge run id, old comments only
    `contest_id`     INT NOT NULL DEFAULT 0,  -- ejudge contest id, old comments only
    `user_id`        INT NOT NULL,            -- author of the run
    `author_user_id` INT NOT NULL,            -- author of the comment
    `lines`          TEXT NOT NULL,
    `comment`        TEXT NOT NULL,
    `is_read`        TINYINT(1) NOT NULL DEFAULT 0,
    `py_run_id`      BIGINT UNSIGNED NULL,    -- pynformatics.runs.id
    PRIMARY KEY (`id`),
    KEY `ix_run_comments_user` (`user_id`, `is_read`, `date`),
    KEY `ix_run_comments_author` (`author_user_id`),
    KEY `ix_run_comments_py_run_id` (`py_run_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 AUTO_INCREMENT=100000;

INSERT INTO pynformatics.run_comments
    (`id`, `date`, `run_id`, `contest_id`, `user_id`, `author_user_id`, `lines`, `comment`, `is_read`, `py_run_id`)
SELECT
    s.`id`, s.`date`, s.`run_id`, s.`contest_id`, s.`user_id`, s.`author_user_id`, s.`lines`, s.`comment`,
    s.`is_read`, s.`py_run_id`
FROM ejudge.mdl_run_comments AS s
WHERE NOT EXISTS (SELECT 1 FROM pynformatics.run_comments AS t WHERE t.`id` = s.`id`);

-- Check: not_copied_or_different must be 0.
SELECT
    COUNT(*) AS source_rows,
    COALESCE(SUM(NOT (
        t.`id` IS NOT NULL
        AND t.`date` <=> s.`date`
        AND t.`run_id` <=> s.`run_id`
        AND t.`contest_id` <=> s.`contest_id`
        AND t.`user_id` <=> s.`user_id`
        AND t.`author_user_id` <=> s.`author_user_id`
        AND BINARY t.`lines` <=> BINARY CONVERT(s.`lines` USING utf8mb4)
        AND BINARY t.`comment` <=> BINARY CONVERT(s.`comment` USING utf8mb4)
        AND t.`is_read` <=> s.`is_read`
        AND t.`py_run_id` <=> s.`py_run_id`
    )), 0) AS not_copied_or_different
FROM ejudge.mdl_run_comments AS s
LEFT JOIN pynformatics.run_comments AS t ON t.`id` = s.`id`;
