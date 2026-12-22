-- Names in Spanish and first month with the euro (NULL: not in the euro area, or an aggregate).
-- Update this table when a country adopts the euro.
SELECT *
FROM (
    VALUES
    ('AT', 'Austria', '1999-01'),
    ('BE', 'Bélgica', '1999-01'),
    ('BG', 'Bulgaria', '2026-01'),
    ('CY', 'Chipre', '2008-01'),
    ('CZ', 'Chequia', NULL),
    ('DE', 'Alemania', '1999-01'),
    ('DK', 'Dinamarca', NULL),
    ('EE', 'Estonia', '2011-01'),
    ('EL', 'Grecia', '2001-01'),
    ('ES', 'España', '1999-01'),
    ('FI', 'Finlandia', '1999-01'),
    ('FR', 'Francia', '1999-01'),
    ('HR', 'Croacia', '2023-01'),
    ('HU', 'Hungría', NULL),
    ('IE', 'Irlanda', '1999-01'),
    ('IT', 'Italia', '1999-01'),
    ('LT', 'Lituania', '2015-01'),
    ('LU', 'Luxemburgo', '1999-01'),
    ('LV', 'Letonia', '2014-01'),
    ('MT', 'Malta', '2008-01'),
    ('NL', 'Países Bajos', '1999-01'),
    ('PL', 'Polonia', NULL),
    ('PT', 'Portugal', '1999-01'),
    ('RO', 'Rumanía', NULL),
    ('SE', 'Suecia', NULL),
    ('SI', 'Eslovenia', '2007-01'),
    ('SK', 'Eslovaquia', '2009-01'),
    ('EA', 'Zona euro', NULL),
    ('EU27_2020', 'Unión Europea', NULL)
) AS countries (geo, geo_name_es, euro_since)
