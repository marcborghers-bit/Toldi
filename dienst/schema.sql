CREATE TABLE IF NOT EXISTS tellers (dag TEXT NOT NULL, soort TEXT NOT NULL, aantal INTEGER NOT NULL, PRIMARY KEY (dag, soort)) WITHOUT ROWID;
CREATE VIEW IF NOT EXISTS overzicht AS SELECT dag, SUM(CASE WHEN soort = 'web' THEN aantal ELSE 0 END) AS nieuw_browser, SUM(CASE WHEN soort = 'app' THEN aantal ELSE 0 END) AS nieuw_app, SUM(CASE WHEN soort = 'beurt' THEN aantal ELSE 0 END) AS oefenbeurten FROM tellers GROUP BY dag ORDER BY dag DESC;
CREATE TABLE IF NOT EXISTS instelling (k TEXT PRIMARY KEY, v TEXT NOT NULL) WITHOUT ROWID;
