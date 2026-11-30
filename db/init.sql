-- =============================================================================
-- Celestial Classifier — relational database schema & seed data (HW4)
-- Executed automatically by the postgres image on FIRST start only
-- (i.e. when the `pgdata` volume is empty).
--
-- Entities & Relationships:
--   One-to-One (1:1):
--     - users              (1) ─── (1) astronomer_profiles
--   One-to-Many (1:N):
--     - categories         (1) ──< (N) classifications
--     - observatories      (1) ──< (N) classifications
--     - classifications    (1) ──< (N) observation_notes
--     - users              (1) ──< (N) classifications
--     - users              (1) ──< (N) observation_notes
--     - observatories      (1) ──< (N) astronomer_profiles
--   Many-to-Many (M:N):
--     - classifications    (M) >─< (N) tags  (via classification_tags)
--
-- Every table is prepopulated with at least 10 records.
-- Demo account credentials:  astronomer / StarGazer2026!
-- =============================================================================

-- 1. Lookup table of every class the AI / API is allowed to assign (14 rows).
CREATE TABLE IF NOT EXISTS categories (
    slug          VARCHAR(64) PRIMARY KEY,
    label         VARCHAR(100) NOT NULL,
    description   TEXT         NOT NULL,
    is_celestial  BOOLEAN      NOT NULL DEFAULT TRUE,
    sort_order    INTEGER      NOT NULL DEFAULT 0
);

INSERT INTO categories (slug, label, description, is_celestial, sort_order) VALUES
    ('black_hole',        'Black Hole',        'A region of spacetime with gravity so strong nothing escapes; often seen as a dark shadow ringed by a glowing accretion disk or relativistic jets.', TRUE, 1),
    ('galaxy',            'Galaxy',            'A gravitationally bound system of billions of stars, gas and dust — spiral, elliptical, lenticular or irregular in shape.', TRUE, 2),
    ('star',              'Star',              'A single luminous sphere of plasma (including our Sun), possibly showing diffraction spikes, flares or a corona.', TRUE, 3),
    ('planet',            'Planet',            'A large body orbiting a star — e.g. Jupiter, Saturn with its rings, Mars, Earth from space or an exoplanet rendering.', TRUE, 4),
    ('moon',              'Moon',              'A natural satellite orbiting a planet, such as Earth''s Moon, Europa or Titan.', TRUE, 5),
    ('nebula',            'Nebula',            'A glowing or dark interstellar cloud of gas and dust: emission, reflection, planetary or dark nebulae.', TRUE, 6),
    ('cosmic_dust',       'Cosmic / Star Dust','Diffuse interstellar dust lanes, dark clouds or dense star-dust fields without one dominant structure.', TRUE, 7),
    ('star_cluster',      'Star Cluster',      'A tightly packed group of stars — open clusters like the Pleiades or globular clusters like M13.', TRUE, 8),
    ('supernova_remnant', 'Supernova Remnant', 'The expanding, filamentary shell of material left after a stellar explosion, e.g. the Crab Nebula.', TRUE, 9),
    ('comet',             'Comet',             'An icy body with a bright coma and one or more tails pointing away from the Sun.', TRUE, 10),
    ('asteroid',          'Asteroid',          'A small rocky or metallic body, typically irregular and cratered, orbiting the Sun.', TRUE, 11),
    ('quasar',            'Quasar',            'An extremely luminous active galactic nucleus powered by a supermassive black hole.', TRUE, 12),
    ('other_celestial',   'Other Celestial',   'A real astronomical object or phenomenon that does not fit the other categories (aurora seen from orbit, pulsar, gravitational lens, etc.).', TRUE, 13),
    ('not_celestial',     'Not Celestial',     'The image does not show an astronomical object — e.g. animals, people, food, buildings or everyday items.', FALSE, 14)
ON CONFLICT (slug) DO NOTHING;

-- 2. Astronomical observatories / telescopes capturing observations (10 rows).
CREATE TABLE IF NOT EXISTS observatories (
    id                SERIAL PRIMARY KEY,
    code              VARCHAR(32)   NOT NULL UNIQUE,
    name              VARCHAR(150)  NOT NULL,
    location          VARCHAR(200)  NOT NULL,
    observatory_type  VARCHAR(32)   NOT NULL CHECK (observatory_type IN ('space', 'ground', 'radio', 'amateur')),
    aperture_meters   NUMERIC(6, 2) CHECK (aperture_meters IS NULL OR aperture_meters > 0),
    description       TEXT,
    created_at        TIMESTAMPTZ   NOT NULL DEFAULT now()
);

INSERT INTO observatories (code, name, location, observatory_type, aperture_meters, description) VALUES
    ('JWST',     'James Webb Space Telescope',     'Sun-Earth L2 Lagrange Point',        'space',   6.50,  'Infrared space observatory optimized for deep-field cosmology, exoplanet atmospheres, and star-forming nebulae.'),
    ('HST',      'Hubble Space Telescope',         'Low Earth Orbit (540 km)',           'space',   2.40,  'Iconic optical and ultraviolet space telescope operating above Earth''s atmosphere since 1990.'),
    ('VLT',      'Very Large Telescope (Paranal)', 'Atacama Desert, Chile',              'ground',  8.20,  'European Southern Observatory flagship optical/infrared array of four 8.2-meter unit telescopes.'),
    ('EHT',      'Event Horizon Telescope',        'Global VLBI Interferometer Array',   'radio',   NULL,  'Earth-sized virtual radio telescope array resolving supermassive black hole event horizons.'),
    ('PALOMAR',  'Palomar Observatory (Hale)',     'San Diego County, California, USA',  'ground',  5.08,  'Historic 200-inch Hale reflecting telescope used for wide-field surveys and deep-sky spectroscopy.'),
    ('BACKYARD', 'Amateur Backyard Rig',           'Local Dark-Sky Site',                'amateur', 0.25,  'Portable 10-inch astrophotography reflector with cooled CMOS sensor for citizen-science observations.'),
    ('KECK',     'W. M. Keck Observatory',         'Mauna Kea, Hawaii, USA',             'ground',  10.00, 'Twin 10-meter segmented-mirror optical and near-infrared telescopes with laser adaptive optics.'),
    ('ALMA',     'Atacama Large Millimeter Array', 'Chajnantor Plateau, Chile',          'radio',   12.00, '66-antenna millimeter/submillimeter interferometer probing cold molecular gas and protoplanetary disks.'),
    ('CHANDRA',  'Chandra X-ray Observatory',      'High Elliptical Earth Orbit',        'space',   1.20,  'High-resolution X-ray space telescope studying supernova remnants, neutron stars, and galaxy clusters.'),
    ('SUBARU',   'Subaru Telescope (NAOJ)',        'Mauna Kea, Hawaii, USA',             'ground',  8.20,  'Wide-field 8.2-meter monolithic-mirror optical/infrared telescope equipped with Hyper Suprime-Cam.')
ON CONFLICT (code) DO NOTHING;

-- 3. Authenticated astronomer user accounts (10 rows).
CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    username      VARCHAR(64)  NOT NULL UNIQUE,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- 4. One-to-One astronomer profile per user (10 rows).
CREATE TABLE IF NOT EXISTS astronomer_profiles (
    id                  SERIAL PRIMARY KEY,
    user_id             INTEGER      NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    full_name           VARCHAR(150),
    affiliation         VARCHAR(200),
    specialization      VARCHAR(150),
    bio                 TEXT,
    home_observatory_id INTEGER      REFERENCES observatories(id) ON DELETE SET NULL,
    orcid               VARCHAR(32),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- 5. Scientific tags for Many-to-Many classification labeling (10 rows).
CREATE TABLE IF NOT EXISTS tags (
    id          SERIAL PRIMARY KEY,
    slug        VARCHAR(64) NOT NULL UNIQUE,
    name        VARCHAR(80) NOT NULL,
    color       VARCHAR(16) NOT NULL DEFAULT '#6366f1',
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO tags (slug, name, color, description) VALUES
    ('deep-field',         'Deep Field',         '#6366f1', 'Ultra-long exposure cosmological deep-sky imaging revealing faint distant galaxies.'),
    ('infrared',           'Infrared',           '#f43f5e', 'Near- or mid-infrared observation penetrating interstellar dust clouds.'),
    ('radio-vlbi',         'Radio VLBI',         '#f59e0b', 'Very Long Baseline Interferometry or millimeter-wave radio reconstruction.'),
    ('star-forming',       'Star-Forming',       '#ec4899', 'Active stellar nursery with ionized gas pillars, protostars, or H II regions.'),
    ('gravitational-lens', 'Gravitational Lens', '#8b5cf6', 'Spacetime curvature bending background light into arcs or Einstein rings.'),
    ('solar-system',       'Solar System',       '#14b8a6', 'Planetary, lunar, cometary, or asteroidal body within our local solar system.'),
    ('high-redshift',      'High Redshift',      '#ef4444', 'Distant early-universe object observed at significant cosmological redshift.'),
    ('messier-catalog',    'Messier Catalog',    '#3b82f6', 'Classic deep-sky object listed in Charles Messier''s 110-object astronomical catalog.'),
    ('x-ray-composite',    'X-Ray Composite',    '#06b6d4', 'High-energy X-ray data revealing superheated plasma, shocks, or compact remnants.'),
    ('citizen-science',    'Citizen Science',    '#10b981', 'Observation contributed or validated with amateur telescopes and community pipelines.')
ON CONFLICT (slug) DO NOTHING;

-- 6. Every image observation and its classification verdict (12 rows).
CREATE TABLE IF NOT EXISTS classifications (
    id                 SERIAL PRIMARY KEY,
    original_name      VARCHAR(255) NOT NULL,
    mime_type          VARCHAR(64)  NOT NULL,
    image_size         INTEGER      NOT NULL CHECK (image_size > 0),
    image_data         BYTEA        NOT NULL,
    category           VARCHAR(64)  NOT NULL REFERENCES categories(slug) ON DELETE RESTRICT,
    observatory_id     INTEGER      REFERENCES observatories(id) ON DELETE SET NULL,
    created_by_user_id INTEGER      REFERENCES users(id) ON DELETE SET NULL,
    confidence         NUMERIC(4,3) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    object_name        VARCHAR(200),
    description        TEXT,
    visual_features    JSONB        NOT NULL DEFAULT '[]'::jsonb,
    fun_fact           TEXT,
    model_used         VARCHAR(100) NOT NULL,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_classifications_category           ON classifications (category);
CREATE INDEX IF NOT EXISTS idx_classifications_observatory_id     ON classifications (observatory_id);
CREATE INDEX IF NOT EXISTS idx_classifications_created_by_user_id ON classifications (created_by_user_id);
CREATE INDEX IF NOT EXISTS idx_classifications_created_at         ON classifications (created_at DESC);

-- 7. Many-to-Many join table: classifications <-> tags (26 rows).
CREATE TABLE IF NOT EXISTS classification_tags (
    classification_id INTEGER     NOT NULL REFERENCES classifications(id) ON DELETE CASCADE,
    tag_id            INTEGER     NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (classification_id, tag_id)
);

-- 8. Peer-review / research notes attached to a classification (12 rows).
CREATE TABLE IF NOT EXISTS observation_notes (
    id                SERIAL PRIMARY KEY,
    classification_id INTEGER      NOT NULL REFERENCES classifications(id) ON DELETE CASCADE,
    author_user_id    INTEGER      REFERENCES users(id) ON DELETE SET NULL,
    author_name       VARCHAR(120) NOT NULL,
    note_type         VARCHAR(32)  NOT NULL DEFAULT 'comment' CHECK (note_type IN ('comment', 'verification', 'correction', 'spectroscopy')),
    content           TEXT         NOT NULL,
    is_verified       BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_observation_notes_classification_id ON observation_notes (classification_id);
CREATE INDEX IF NOT EXISTS idx_observation_notes_author_user_id    ON observation_notes (author_user_id);
CREATE INDEX IF NOT EXISTS idx_observation_notes_created_at        ON observation_notes (created_at DESC);

-- 9. Seed 10 users + 10 1:1 profiles, 12 classifications, 26 M:N tag links, 12 notes
DO $$
DECLARE
    pw_hash    CONSTANT VARCHAR(255) := '$2b$10$JKiMLDuBVlcRQlOERlvrlu484dhE8ZVCRSX8nKEZkofTXoAGX8oaO';
    sample_png CONSTANT BYTEA := decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
    u_astro INTEGER; u_elena INTEGER; u_marcus INTEGER; u_priya INTEGER; u_kenji INTEGER;
    u_lukas INTEGER; u_amina INTEGER; u_carlos INTEGER; u_sofia INTEGER; u_david INTEGER;
    obs_jwst INTEGER; obs_hst INTEGER; obs_vlt INTEGER; obs_eht INTEGER; obs_palomar INTEGER;
    obs_backyard INTEGER; obs_keck INTEGER; obs_alma INTEGER; obs_chandra INTEGER; obs_subaru INTEGER;
    c1 INTEGER; c2 INTEGER; c3 INTEGER; c4 INTEGER; c5 INTEGER; c6 INTEGER;
    c7 INTEGER; c8 INTEGER; c9 INTEGER; c10 INTEGER; c11 INTEGER; c12 INTEGER;
BEGIN
    SELECT id INTO obs_jwst     FROM observatories WHERE code = 'JWST';
    SELECT id INTO obs_hst      FROM observatories WHERE code = 'HST';
    SELECT id INTO obs_vlt      FROM observatories WHERE code = 'VLT';
    SELECT id INTO obs_eht      FROM observatories WHERE code = 'EHT';
    SELECT id INTO obs_palomar  FROM observatories WHERE code = 'PALOMAR';
    SELECT id INTO obs_backyard FROM observatories WHERE code = 'BACKYARD';
    SELECT id INTO obs_keck     FROM observatories WHERE code = 'KECK';
    SELECT id INTO obs_alma     FROM observatories WHERE code = 'ALMA';
    SELECT id INTO obs_chandra  FROM observatories WHERE code = 'CHANDRA';
    SELECT id INTO obs_subaru   FROM observatories WHERE code = 'SUBARU';

    IF NOT EXISTS (SELECT 1 FROM users LIMIT 1) THEN
        INSERT INTO users (username, email, password_hash) VALUES ('astronomer',       'astronomer@celestial.org',       pw_hash) RETURNING id INTO u_astro;
        INSERT INTO users (username, email, password_hash) VALUES ('elena_rostova',    'elena.rostova@celestial.org',    pw_hash) RETURNING id INTO u_elena;
        INSERT INTO users (username, email, password_hash) VALUES ('marcus_vance',     'marcus.vance@celestial.org',     pw_hash) RETURNING id INTO u_marcus;
        INSERT INTO users (username, email, password_hash) VALUES ('priya_nair',       'priya.nair@celestial.org',       pw_hash) RETURNING id INTO u_priya;
        INSERT INTO users (username, email, password_hash) VALUES ('kenji_sato',       'kenji.sato@celestial.org',       pw_hash) RETURNING id INTO u_kenji;
        INSERT INTO users (username, email, password_hash) VALUES ('lukas_lindqvist',  'lukas.lindqvist@celestial.org',  pw_hash) RETURNING id INTO u_lukas;
        INSERT INTO users (username, email, password_hash) VALUES ('amina_tulegenova', 'amina.tulegenova@celestial.org', pw_hash) RETURNING id INTO u_amina;
        INSERT INTO users (username, email, password_hash) VALUES ('carlos_mendez',    'carlos.mendez@celestial.org',    pw_hash) RETURNING id INTO u_carlos;
        INSERT INTO users (username, email, password_hash) VALUES ('sofia_chen',       'sofia.chen@celestial.org',       pw_hash) RETURNING id INTO u_sofia;
        INSERT INTO users (username, email, password_hash) VALUES ('david_okafor',     'david.okafor@celestial.org',     pw_hash) RETURNING id INTO u_david;

        INSERT INTO astronomer_profiles (user_id, full_name, affiliation, specialization, bio, home_observatory_id, orcid) VALUES
            (u_astro,  'Dr. Aria Kovalenko',   'KBTU Deep-Space Informatics Lab',          'Extragalactic Morphology & AI Surveys', 'Lead observatory curator cataloging deep-sky targets and multi-wavelength detections.', obs_jwst,     '0000-0002-1825-0097'),
            (u_elena,  'Dr. Elena Rostova',    'Space Telescope Science Institute',        'Local Group Spiral Galaxies',           'Specializes in resolved stellar populations and wide-field HST mosaics.',               obs_hst,      '0000-0001-6421-3301'),
            (u_marcus, 'Prof. Marcus Vance',   'European Southern Observatory',            'Optical & NIR Spectroscopy',            'Measures radial velocities and chemical abundances across star-forming regions.',       obs_vlt,      '0000-0003-2941-8812'),
            (u_priya,  'Dr. Priya Nair',       'Goddard Space Flight Center',              'Infrared Protostars & Nebulae',         'Studies embedded Herbig-Haro jets and molecular clouds with NIRCam and MIRI.',          obs_jwst,     '0000-0002-7745-1904'),
            (u_kenji,  'Dr. Kenji Sato',       'National Astronomical Observatory of Japan','Relativistic Jets & VLBI',             'Models magnetically arrested accretion disks around supermassive black holes.',         obs_eht,      '0000-0002-5108-4429'),
            (u_lukas,  'Lukas Lindqvist',      'Nordic Citizen Astronomy Network',         'Narrowband Astrophotography',           'Captures long-exposure H-alpha and O III images of supernova remnants.',                obs_backyard, '0000-0003-8820-1156'),
            (u_amina,  'Dr. Amina Tulegenova', 'Fesenkov Astrophysical Institute',         'Active Galactic Nuclei & Quasars',      'Investigates high-redshift quasars and gravitational lensing arcs.',                    obs_subaru,   '0000-0001-9304-7721'),
            (u_carlos, 'Dr. Carlos Mendez',    'ALMA Science Operations',                  'Protoplanetary Disks & Exoplanets',     'Analyzes submillimeter dust rings and planet-forming gaps around young stars.',         obs_alma,     '0000-0002-3419-6608'),
            (u_sofia,  'Dr. Sofia Chen',       'Harvard-Smithsonian CfA',                  'High-Energy X-ray Astrophysics',        'Maps shock fronts and pulsar wind nebulae in X-ray wavelengths.',                       obs_chandra,  '0000-0001-4829-5503'),
            (u_david,  'Dr. David Okafor',     'Caltech Optical Observatories',            'Small Solar System Bodies',             'Tracks near-Earth asteroids, long-period comets, and outer-planet moons.',              obs_palomar,  '0000-0003-1174-9082');
    ELSE
        SELECT id INTO u_astro  FROM users WHERE username = 'astronomer';
        SELECT id INTO u_elena  FROM users WHERE username = 'elena_rostova';
        SELECT id INTO u_marcus FROM users WHERE username = 'marcus_vance';
        SELECT id INTO u_priya  FROM users WHERE username = 'priya_nair';
        SELECT id INTO u_kenji  FROM users WHERE username = 'kenji_sato';
        SELECT id INTO u_lukas  FROM users WHERE username = 'lukas_lindqvist';
        SELECT id INTO u_amina  FROM users WHERE username = 'amina_tulegenova';
        SELECT id INTO u_carlos FROM users WHERE username = 'carlos_mendez';
        SELECT id INTO u_sofia  FROM users WHERE username = 'sofia_chen';
        SELECT id INTO u_david  FROM users WHERE username = 'david_okafor';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM classifications LIMIT 1) THEN
        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('andromeda_m31_mosaic.png', 'image/png', octet_length(sample_png), sample_png, 'galaxy', obs_hst, u_elena, 0.985, 'Andromeda Galaxy (M31)',
                'A barred spiral galaxy located approximately 2.5 million light-years from Earth, showing a luminous bulge and sweeping dust-rich spiral arms.',
                '["bright galactic core", "sweeping spiral arms", "dark dust lanes", "satellite companions"]'::jsonb,
                'Andromeda contains roughly one trillion stars and is projected to merge with the Milky Way in about 4.5 billion years.', 'seed-catalog') RETURNING id INTO c1;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('carina_cosmic_cliffs.png', 'image/png', octet_length(sample_png), sample_png, 'nebula', obs_jwst, u_priya, 0.992, 'Carina Nebula — Cosmic Cliffs (NGC 3324)',
                'Near-infrared view of the edge of a giant gaseous star-forming cavity sculpted by intense ultraviolet radiation and stellar winds.',
                '["ionized gas ridge", "infrared protostars", "dust pillars", "diffraction spikes"]'::jsonb,
                'The tallest dust peaks along the Cosmic Cliffs span roughly 7 light-years from base to tip.', 'seed-catalog') RETURNING id INTO c2;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('m87_star_ring.png', 'image/png', octet_length(sample_png), sample_png, 'black_hole', obs_eht, u_kenji, 0.978, 'Messier 87* (M87*)',
                'Direct 1.3 mm radio interferometric reconstruction of the supermassive black hole shadow and asymmetric lensed photon ring at the core of M87.',
                '["dark central shadow", "asymmetric photon ring", "relativistic beaming"]'::jsonb,
                'M87* has a mass of roughly 6.5 billion Suns and was the first black hole ever directly imaged in 2019.', 'seed-catalog') RETURNING id INTO c3;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('crab_nebula_m1.png', 'image/png', octet_length(sample_png), sample_png, 'supernova_remnant', obs_chandra, u_sofia, 0.964, 'Crab Nebula (M1)',
                'Expanding filamentary shell of ionized gas and synchrotron emission powered by a rapidly spinning central pulsar.',
                '["filamentary shell", "synchrotron glow", "central pulsar wind"]'::jsonb,
                'The supernova that formed the Crab Nebula was recorded as a bright guest star by astronomers in 1054 AD.', 'seed-catalog') RETURNING id INTO c4;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('smacs_0723_deep_field.png', 'image/png', octet_length(sample_png), sample_png, 'galaxy', obs_jwst, u_astro, 0.991, 'SMACS 0723 Galaxy Cluster Deep Field',
                'Thousands of ancient galaxies magnified and warped into glowing arcs by the immense gravitational field of a foreground cluster.',
                '["lensed galaxy arcs", "six-point diffraction spikes", "dense cluster core"]'::jsonb,
                'This deep-field patch covers an area of sky roughly the size of a grain of sand held at arm''s length.', 'seed-catalog') RETURNING id INTO c5;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('pillars_of_creation_m16.png', 'image/png', octet_length(sample_png), sample_png, 'nebula', obs_jwst, u_priya, 0.988, 'Pillars of Creation (Eagle Nebula M16)',
                'Towering trunks of cool molecular hydrogen and cosmic dust where newly forming stars shine brightly in near-infrared light.',
                '["dense dust columns", "red knot protostars", "photoevaporating edges"]'::jsonb,
                'The leftmost pillar alone stretches roughly 4 to 5 light-years in length.', 'seed-catalog') RETURNING id INTO c6;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('pleiades_m45_cluster.png', 'image/png', octet_length(sample_png), sample_png, 'star_cluster', obs_subaru, u_lukas, 0.972, 'Pleiades Open Cluster (M45)',
                'Hot, luminous B-type stars shrouded in wispy blue reflection nebulae as the cluster drifts through an interstellar dust cloud.',
                '["blue reflection wisps", "bright blue-white stars", "open cluster grouping"]'::jsonb,
                'Also known as the Seven Sisters, the Pleiades actually contains more than 1,000 confirmed member stars.', 'seed-catalog') RETURNING id INTO c7;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('saturn_cassini_rings.png', 'image/png', octet_length(sample_png), sample_png, 'planet', obs_hst, u_david, 0.996, 'Saturn & Ring System',
                'Gas giant banded in pale gold ammonia clouds encircled by an expansive ice-rich ring system split by the Cassini Division.',
                '["concentric icy rings", "Cassini division", "atmospheric cloud bands"]'::jsonb,
                'Saturn''s mean density is lower than liquid water — about 0.687 grams per cubic centimeter.', 'seed-catalog') RETURNING id INTO c8;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('europa_icy_crust.png', 'image/png', octet_length(sample_png), sample_png, 'moon', obs_keck, u_carlos, 0.953, 'Europa (Jovian Moon)',
                'Smooth water-ice crust crisscrossed by reddish-brown tectonic lineae concealing a global subsurface saltwater ocean.',
                '["fractured ice plains", "reddish lineae ridges", "low crater count"]'::jsonb,
                'Europa''s hidden ocean is estimated to hold roughly twice as much liquid water as all of Earth''s oceans combined.', 'seed-catalog') RETURNING id INTO c9;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('neowise_c2020_f3.png', 'image/png', octet_length(sample_png), sample_png, 'comet', obs_backyard, u_lukas, 0.961, 'Comet C/2020 F3 (NEOWISE)',
                'Bright long-period comet displaying a golden curved dust tail alongside a faint, straight blue-tinted ionized gas tail.',
                '["bright coma nucleus", "broad curved dust tail", "straight blue ion tail"]'::jsonb,
                'Comet NEOWISE will not return to the inner solar system for roughly 6,800 years.', 'seed-catalog') RETURNING id INTO c10;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('quasar_3c273_jet.png', 'image/png', octet_length(sample_png), sample_png, 'quasar', obs_alma, u_amina, 0.947, 'Quasar 3C 273',
                'Blazing active galactic nucleus launching a 200,000-light-year relativistic plasma jet visible across radio, optical, and X-ray bands.',
                '["blinding point-like core", "collimated relativistic jet", "faint host halo"]'::jsonb,
                '3C 273 was the first quasar ever identified in 1963 and shines about 4 trillion times brighter than our Sun.', 'seed-catalog') RETURNING id INTO c11;

        INSERT INTO classifications (original_name, mime_type, image_size, image_data, category, observatory_id, created_by_user_id, confidence, object_name, description, visual_features, fun_fact, model_used)
        VALUES ('horsehead_barnard33_dust.png', 'image/png', octet_length(sample_png), sample_png, 'cosmic_dust', obs_vlt, u_marcus, 0.969, 'Horsehead Nebula (Barnard 33)',
                'Dense silhouette of opaque dark interstellar dust sculpted against the glowing crimson hydrogen emission backdrop of IC 434.',
                '["opaque dark silhouette", "crimson H-alpha backdrop", "bright rim illumination"]'::jsonb,
                'Ultraviolet light from nearby star Sigma Orionis will gradually erode the Horsehead cloud over the next 5 million years.', 'seed-catalog') RETURNING id INTO c12;

        -- Many-to-Many classification_tags links (26 rows)
        INSERT INTO classification_tags (classification_id, tag_id)
        SELECT v.cid, t.id
        FROM (VALUES
            (c1, 'messier-catalog'), (c1, 'deep-field'),
            (c2, 'infrared'), (c2, 'star-forming'),
            (c3, 'radio-vlbi'), (c3, 'messier-catalog'), (c3, 'gravitational-lens'),
            (c4, 'messier-catalog'), (c4, 'x-ray-composite'),
            (c5, 'deep-field'), (c5, 'infrared'), (c5, 'gravitational-lens'), (c5, 'high-redshift'),
            (c6, 'infrared'), (c6, 'star-forming'), (c6, 'messier-catalog'),
            (c7, 'messier-catalog'), (c7, 'citizen-science'),
            (c8, 'solar-system'),
            (c9, 'solar-system'), (c9, 'infrared'),
            (c10, 'solar-system'), (c10, 'citizen-science'),
            (c11, 'radio-vlbi'), (c11, 'high-redshift'), (c11, 'x-ray-composite'),
            (c12, 'star-forming'), (c12, 'infrared'), (c12, 'deep-field')
        ) AS v(cid, slug)
        JOIN tags t ON t.slug = v.slug
        ON CONFLICT DO NOTHING;

        -- 12 peer-review observation notes
        INSERT INTO observation_notes (classification_id, author_user_id, author_name, note_type, content, is_verified) VALUES
            (c1,  u_elena,  'Dr. Elena Rostova',    'verification', 'Confirmed M31 morphology and satellite dwarf galaxies M32 and M110 in the wide-field mosaic.', TRUE),
            (c1,  u_marcus, 'Prof. Marcus Vance',   'spectroscopy', 'Blueshift radial velocity measured at -301 km/s consistent with Local Group approach.', TRUE),
            (c2,  u_priya,  'Dr. Priya Nair',       'verification', 'NIRCam F090W/F444W composite clearly resolves embedded Herbig-Haro outflows along the ridge.', TRUE),
            (c3,  u_kenji,  'Dr. Kenji Sato',       'spectroscopy', '230 GHz linear polarization map aligns closely with magnetically arrested accretion disk models.', TRUE),
            (c4,  u_lukas,  'Lukas Lindqvist',      'comment',      'Recommended follow-up exposure in O III narrowband to track outer filament expansion velocity.', FALSE),
            (c4,  u_sofia,  'Dr. Sofia Chen',       'verification', 'Chandra 0.5–7 keV image clearly traces the equatorial torus and polar jets around PSR B0531+21.', TRUE),
            (c5,  u_astro,  'Dr. Aria Kovalenko',   'spectroscopy', 'NIRSpec multi-shutter spectroscopy confirms oxygen emission lines at z > 7.6 in lensed arc.', TRUE),
            (c6,  u_priya,  'Dr. Priya Nair',       'comment',      'Compare NIRCam pillar tips against 2014 HST WFC3 frames to quantify dust erosion over a decade.', FALSE),
            (c7,  u_lukas,  'Lukas Lindqvist',      'correction',   'Dust filaments are an unrelated interstellar cloud the cluster is passing through, not natal gas.', TRUE),
            (c8,  u_david,  'Dr. David Okafor',     'verification', 'Ring spoke features detected along the B-ring during equinox approach window.', TRUE),
            (c11, u_amina,  'Dr. Amina Tulegenova', 'spectroscopy', 'Broad H-beta and Balmer continuum emission confirmed at cosmological redshift z = 0.158.', TRUE),
            (c12, u_marcus, 'Prof. Marcus Vance',   'comment',      'High-contrast silhouette ideal for calibrating mid-infrared extinction curves across Orion B.', FALSE);
    END IF;
END $$;
