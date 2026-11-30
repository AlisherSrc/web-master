"""Database engine, session management, and idempotent schema bootstrap + seeding."""

from __future__ import annotations

import base64
import logging
import time
from collections.abc import Iterator
from decimal import Decimal

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models import (
    AstronomerProfile,
    Base,
    Category,
    Classification,
    ObservationNote,
    Observatory,
    Tag,
    User,
    classification_tags,
)

log = logging.getLogger("celestial.db")

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

# Bcrypt hash for seeded demo password: "StarGazer2026!"
SEED_PASSWORD_HASH = "$2b$10$JKiMLDuBVlcRQlOERlvrlu484dhE8ZVCRSX8nKEZkofTXoAGX8oaO"

# Valid 1x1 PNG placeholder for seeded catalog entries
SEED_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

DEFAULT_CATEGORIES: list[dict] = [
    {"slug": "black_hole", "label": "Black Hole", "description": "A region of spacetime with gravity so strong nothing escapes; often seen as a dark shadow ringed by a glowing accretion disk or relativistic jets.", "is_celestial": True, "sort_order": 1},
    {"slug": "galaxy", "label": "Galaxy", "description": "A gravitationally bound system of billions of stars, gas and dust — spiral, elliptical, lenticular or irregular in shape.", "is_celestial": True, "sort_order": 2},
    {"slug": "star", "label": "Star", "description": "A single luminous sphere of plasma (including our Sun), possibly showing diffraction spikes, flares or a corona.", "is_celestial": True, "sort_order": 3},
    {"slug": "planet", "label": "Planet", "description": "A large body orbiting a star — e.g. Jupiter, Saturn with its rings, Mars, Earth from space or an exoplanet rendering.", "is_celestial": True, "sort_order": 4},
    {"slug": "moon", "label": "Moon", "description": "A natural satellite orbiting a planet, such as Earth's Moon, Europa or Titan.", "is_celestial": True, "sort_order": 5},
    {"slug": "nebula", "label": "Nebula", "description": "A glowing or dark interstellar cloud of gas and dust: emission, reflection, planetary or dark nebulae.", "is_celestial": True, "sort_order": 6},
    {"slug": "cosmic_dust", "label": "Cosmic / Star Dust", "description": "Diffuse interstellar dust lanes, dark clouds or dense star-dust fields without one dominant structure.", "is_celestial": True, "sort_order": 7},
    {"slug": "star_cluster", "label": "Star Cluster", "description": "A tightly packed group of stars — open clusters like the Pleiades or globular clusters like M13.", "is_celestial": True, "sort_order": 8},
    {"slug": "supernova_remnant", "label": "Supernova Remnant", "description": "The expanding, filamentary shell of material left after a stellar explosion, e.g. the Crab Nebula.", "is_celestial": True, "sort_order": 9},
    {"slug": "comet", "label": "Comet", "description": "An icy body with a bright coma and one or more tails pointing away from the Sun.", "is_celestial": True, "sort_order": 10},
    {"slug": "asteroid", "label": "Asteroid", "description": "A small rocky or metallic body, typically irregular and cratered, orbiting the Sun.", "is_celestial": True, "sort_order": 11},
    {"slug": "quasar", "label": "Quasar", "description": "An extremely luminous active galactic nucleus powered by a supermassive black hole.", "is_celestial": True, "sort_order": 12},
    {"slug": "other_celestial", "label": "Other Celestial", "description": "A real astronomical object or phenomenon that does not fit the other categories (aurora seen from orbit, pulsar, gravitational lens, etc.).", "is_celestial": True, "sort_order": 13},
    {"slug": "not_celestial", "label": "Not Celestial", "description": "The image does not show an astronomical object — e.g. animals, people, food, buildings or everyday items.", "is_celestial": False, "sort_order": 14},
]

DEFAULT_OBSERVATORIES: list[dict] = [
    {"code": "JWST", "name": "James Webb Space Telescope", "location": "Sun-Earth L2 Lagrange Point", "observatory_type": "space", "aperture_meters": Decimal("6.50"), "description": "Infrared space observatory optimized for deep-field cosmology, exoplanet atmospheres, and star-forming nebulae."},
    {"code": "HST", "name": "Hubble Space Telescope", "location": "Low Earth Orbit (540 km)", "observatory_type": "space", "aperture_meters": Decimal("2.40"), "description": "Iconic optical and ultraviolet space telescope operating above Earth's atmosphere since 1990."},
    {"code": "VLT", "name": "Very Large Telescope (Paranal)", "location": "Atacama Desert, Chile", "observatory_type": "ground", "aperture_meters": Decimal("8.20"), "description": "European Southern Observatory flagship optical/infrared array of four 8.2-meter unit telescopes."},
    {"code": "EHT", "name": "Event Horizon Telescope", "location": "Global VLBI Interferometer Array", "observatory_type": "radio", "aperture_meters": None, "description": "Earth-sized virtual radio telescope array resolving supermassive black hole event horizons."},
    {"code": "PALOMAR", "name": "Palomar Observatory (Hale)", "location": "San Diego County, California, USA", "observatory_type": "ground", "aperture_meters": Decimal("5.08"), "description": "Historic 200-inch Hale reflecting telescope used for wide-field surveys and deep-sky spectroscopy."},
    {"code": "BACKYARD", "name": "Amateur Backyard Rig", "location": "Local Dark-Sky Site", "observatory_type": "amateur", "aperture_meters": Decimal("0.25"), "description": "Portable 10-inch astrophotography reflector with cooled CMOS sensor for citizen-science observations."},
    {"code": "KECK", "name": "W. M. Keck Observatory", "location": "Mauna Kea, Hawaii, USA", "observatory_type": "ground", "aperture_meters": Decimal("10.00"), "description": "Twin 10-meter segmented-mirror optical and near-infrared telescopes with laser adaptive optics."},
    {"code": "ALMA", "name": "Atacama Large Millimeter Array", "location": "Chajnantor Plateau, Chile", "observatory_type": "radio", "aperture_meters": Decimal("12.00"), "description": "66-antenna millimeter/submillimeter interferometer probing cold molecular gas and protoplanetary disks."},
    {"code": "CHANDRA", "name": "Chandra X-ray Observatory", "location": "High Elliptical Earth Orbit", "observatory_type": "space", "aperture_meters": Decimal("1.20"), "description": "High-resolution X-ray space telescope studying supernova remnants, neutron stars, and galaxy clusters."},
    {"code": "SUBARU", "name": "Subaru Telescope (NAOJ)", "location": "Mauna Kea, Hawaii, USA", "observatory_type": "ground", "aperture_meters": Decimal("8.20"), "description": "Wide-field 8.2-meter monolithic-mirror optical/infrared telescope equipped with Hyper Suprime-Cam."},
]

DEFAULT_USERS: list[dict] = [
    {"username": "astronomer", "email": "astronomer@celestial.org", "full_name": "Dr. Aria Kovalenko", "affiliation": "KBTU Deep-Space Informatics Lab", "specialization": "Extragalactic Morphology & AI Surveys", "bio": "Lead observatory curator cataloging deep-sky targets and multi-wavelength detections.", "home_obs": "JWST", "orcid": "0000-0002-1825-0097"},
    {"username": "elena_rostova", "email": "elena.rostova@celestial.org", "full_name": "Dr. Elena Rostova", "affiliation": "Space Telescope Science Institute", "specialization": "Local Group Spiral Galaxies", "bio": "Specializes in resolved stellar populations and wide-field HST mosaics.", "home_obs": "HST", "orcid": "0000-0001-6421-3301"},
    {"username": "marcus_vance", "email": "marcus.vance@celestial.org", "full_name": "Prof. Marcus Vance", "affiliation": "European Southern Observatory", "specialization": "Optical & NIR Spectroscopy", "bio": "Measures radial velocities and chemical abundances across active star-forming regions.", "home_obs": "VLT", "orcid": "0000-0003-2941-8812"},
    {"username": "priya_nair", "email": "priya.nair@celestial.org", "full_name": "Dr. Priya Nair", "affiliation": "Goddard Space Flight Center", "specialization": "Infrared Protostars & Nebulae", "bio": "Studies embedded Herbig-Haro jets and molecular clouds with NIRCam and MIRI.", "home_obs": "JWST", "orcid": "0000-0002-7745-1904"},
    {"username": "kenji_sato", "email": "kenji.sato@celestial.org", "full_name": "Dr. Kenji Sato", "affiliation": "National Astronomical Observatory of Japan", "specialization": "Relativistic Jets & VLBI", "bio": "Models magnetically arrested accretion disks around supermassive black holes.", "home_obs": "EHT", "orcid": "0000-0002-5108-4429"},
    {"username": "lukas_lindqvist", "email": "lukas.lindqvist@celestial.org", "full_name": "Lukas Lindqvist", "affiliation": "Nordic Citizen Astronomy Network", "specialization": "Narrowband Astrophotography", "bio": "Captures long-exposure H-alpha and O III images of supernova remnants from dark-sky sites.", "home_obs": "BACKYARD", "orcid": "0000-0003-8820-1156"},
    {"username": "amina_tulegenova", "email": "amina.tulegenova@celestial.org", "full_name": "Dr. Amina Tulegenova", "affiliation": "Fesenkov Astrophysical Institute", "specialization": "Active Galactic Nuclei & Quasars", "bio": "Investigates high-redshift quasars and gravitational lensing arcs.", "home_obs": "SUBARU", "orcid": "0000-0001-9304-7721"},
    {"username": "carlos_mendez", "email": "carlos.mendez@celestial.org", "full_name": "Dr. Carlos Mendez", "affiliation": "ALMA Science Operations", "specialization": "Protoplanetary Disks & Exoplanets", "bio": "Analyzes submillimeter dust rings and planet-forming gaps around young stars.", "home_obs": "ALMA", "orcid": "0000-0002-3419-6608"},
    {"username": "sofia_chen", "email": "sofia.chen@celestial.org", "full_name": "Dr. Sofia Chen", "affiliation": "Harvard-Smithsonian CfA", "specialization": "High-Energy X-ray Astrophysics", "bio": "Maps shock fronts and pulsar wind nebulae in X-ray wavelengths.", "home_obs": "CHANDRA", "orcid": "0000-0001-4829-5503"},
    {"username": "david_okafor", "email": "david.okafor@celestial.org", "full_name": "Dr. David Okafor", "affiliation": "Caltech Optical Observatories", "specialization": "Small Solar System Bodies", "bio": "Tracks near-Earth asteroids, long-period comets, and outer-planet moons.", "home_obs": "PALOMAR", "orcid": "0000-0003-1174-9082"},
]

DEFAULT_TAGS: list[dict] = [
    {"slug": "deep-field", "name": "Deep Field", "color": "#6366f1", "description": "Ultra-long exposure cosmological deep-sky imaging revealing faint distant galaxies."},
    {"slug": "infrared", "name": "Infrared", "color": "#f43f5e", "description": "Near- or mid-infrared observation penetrating interstellar dust clouds."},
    {"slug": "radio-vlbi", "name": "Radio VLBI", "color": "#f59e0b", "description": "Very Long Baseline Interferometry or millimeter-wave radio reconstruction."},
    {"slug": "star-forming", "name": "Star-Forming", "color": "#ec4899", "description": "Active stellar nursery with ionized gas pillars, protostars, or H II regions."},
    {"slug": "gravitational-lens", "name": "Gravitational Lens", "color": "#8b5cf6", "description": "Spacetime curvature bending background light into arcs or Einstein rings."},
    {"slug": "solar-system", "name": "Solar System", "color": "#14b8a6", "description": "Planetary, lunar, cometary, or asteroidal body within our local solar system."},
    {"slug": "high-redshift", "name": "High Redshift", "color": "#ef4444", "description": "Distant early-universe object observed at significant cosmological redshift."},
    {"slug": "messier-catalog", "name": "Messier Catalog", "color": "#3b82f6", "description": "Classic deep-sky object listed in Charles Messier's 110-object astronomical catalog."},
    {"slug": "x-ray-composite", "name": "X-Ray Composite", "color": "#06b6d4", "description": "High-energy X-ray data revealing superheated plasma, shocks, or compact remnants."},
    {"slug": "citizen-science", "name": "Citizen Science", "color": "#10b981", "description": "Observation contributed or validated with amateur telescopes and community pipelines."},
]

DEFAULT_CLASSIFICATIONS: list[dict] = [
    {
        "original_name": "andromeda_m31_mosaic.png",
        "category": "galaxy",
        "obs_code": "HST",
        "username": "elena_rostova",
        "confidence": Decimal("0.985"),
        "object_name": "Andromeda Galaxy (M31)",
        "description": "A barred spiral galaxy located approximately 2.5 million light-years from Earth, showing a luminous bulge and sweeping dust-rich spiral arms.",
        "visual_features": ["bright galactic core", "sweeping spiral arms", "dark dust lanes", "satellite companions"],
        "fun_fact": "Andromeda contains roughly one trillion stars and is projected to merge with the Milky Way in about 4.5 billion years.",
        "tags": ["messier-catalog", "deep-field"],
    },
    {
        "original_name": "carina_cosmic_cliffs.png",
        "category": "nebula",
        "obs_code": "JWST",
        "username": "priya_nair",
        "confidence": Decimal("0.992"),
        "object_name": "Carina Nebula — Cosmic Cliffs (NGC 3324)",
        "description": "Near-infrared view of the edge of a giant gaseous star-forming cavity sculpted by intense ultraviolet radiation and stellar winds.",
        "visual_features": ["ionized gas ridge", "infrared protostars", "dust pillars", "diffraction spikes"],
        "fun_fact": "The tallest dust peaks along the Cosmic Cliffs span roughly 7 light-years from base to tip.",
        "tags": ["infrared", "star-forming"],
    },
    {
        "original_name": "m87_star_ring.png",
        "category": "black_hole",
        "obs_code": "EHT",
        "username": "kenji_sato",
        "confidence": Decimal("0.978"),
        "object_name": "Messier 87* (M87*)",
        "description": "Direct 1.3 mm radio interferometric reconstruction of the supermassive black hole shadow and asymmetric lensed photon ring at the core of M87.",
        "visual_features": ["dark central shadow", "asymmetric photon ring", "relativistic beaming"],
        "fun_fact": "M87* has a mass of roughly 6.5 billion Suns and was the first black hole ever directly imaged in 2019.",
        "tags": ["radio-vlbi", "messier-catalog", "gravitational-lens"],
    },
    {
        "original_name": "crab_nebula_m1.png",
        "category": "supernova_remnant",
        "obs_code": "CHANDRA",
        "username": "sofia_chen",
        "confidence": Decimal("0.964"),
        "object_name": "Crab Nebula (M1)",
        "description": "Expanding filamentary shell of ionized gas and synchrotron emission powered by a rapidly spinning central pulsar.",
        "visual_features": ["filamentary shell", "synchrotron glow", "central pulsar wind"],
        "fun_fact": "The supernova that formed the Crab Nebula was recorded as a bright guest star by astronomers in 1054 AD.",
        "tags": ["messier-catalog", "x-ray-composite"],
    },
    {
        "original_name": "smacs_0723_deep_field.png",
        "category": "galaxy",
        "obs_code": "JWST",
        "username": "astronomer",
        "confidence": Decimal("0.991"),
        "object_name": "SMACS 0723 Galaxy Cluster Deep Field",
        "description": "Thousands of ancient galaxies magnified and warped into glowing arcs by the immense gravitational field of a foreground cluster.",
        "visual_features": ["lensed galaxy arcs", "six-point diffraction spikes", "dense cluster core"],
        "fun_fact": "This deep-field patch covers an area of sky roughly the size of a grain of sand held at arm's length.",
        "tags": ["deep-field", "infrared", "gravitational-lens", "high-redshift"],
    },
    {
        "original_name": "pillars_of_creation_m16.png",
        "category": "nebula",
        "obs_code": "JWST",
        "username": "priya_nair",
        "confidence": Decimal("0.988"),
        "object_name": "Pillars of Creation (Eagle Nebula M16)",
        "description": "Towering trunks of cool molecular hydrogen and cosmic dust where newly forming stars shine brightly in near-infrared light.",
        "visual_features": ["dense dust columns", "red knot protostars", "photoevaporating edges"],
        "fun_fact": "The leftmost pillar alone stretches roughly 4 to 5 light-years in length.",
        "tags": ["infrared", "star-forming", "messier-catalog"],
    },
    {
        "original_name": "pleiades_m45_cluster.png",
        "category": "star_cluster",
        "obs_code": "SUBARU",
        "username": "lukas_lindqvist",
        "confidence": Decimal("0.972"),
        "object_name": "Pleiades Open Cluster (M45)",
        "description": "Hot, luminous B-type stars shrouded in wispy blue reflection nebulae as the cluster drifts through an interstellar dust cloud.",
        "visual_features": ["blue reflection wisps", "bright blue-white stars", "open cluster grouping"],
        "fun_fact": "Also known as the Seven Sisters, the Pleiades actually contains more than 1,000 confirmed member stars.",
        "tags": ["messier-catalog", "citizen-science"],
    },
    {
        "original_name": "saturn_cassini_rings.png",
        "category": "planet",
        "obs_code": "HST",
        "username": "david_okafor",
        "confidence": Decimal("0.996"),
        "object_name": "Saturn & Ring System",
        "description": "Gas giant banded in pale gold ammonia clouds encircled by an expansive ice-rich ring system split by the Cassini Division.",
        "visual_features": ["concentric icy rings", "Cassini division", "atmospheric cloud bands"],
        "fun_fact": "Saturn's mean density is lower than liquid water — about 0.687 grams per cubic centimeter.",
        "tags": ["solar-system"],
    },
    {
        "original_name": "europa_icy_crust.png",
        "category": "moon",
        "obs_code": "KECK",
        "username": "carlos_mendez",
        "confidence": Decimal("0.953"),
        "object_name": "Europa (Jovian Moon)",
        "description": "Smooth water-ice crust crisscrossed by reddish-brown tectonic lineae concealing a global subsurface saltwater ocean.",
        "visual_features": ["fractured ice plains", "reddish lineae ridges", "low crater count"],
        "fun_fact": "Europa's hidden ocean is estimated to hold roughly twice as much liquid water as all of Earth's oceans combined.",
        "tags": ["solar-system", "infrared"],
    },
    {
        "original_name": "neowise_c2020_f3.png",
        "category": "comet",
        "obs_code": "BACKYARD",
        "username": "lukas_lindqvist",
        "confidence": Decimal("0.961"),
        "object_name": "Comet C/2020 F3 (NEOWISE)",
        "description": "Bright long-period comet displaying a golden curved dust tail alongside a faint, straight blue-tinted ionized gas tail.",
        "visual_features": ["bright coma nucleus", "broad curved dust tail", "straight blue ion tail"],
        "fun_fact": "Comet NEOWISE will not return to the inner solar system for roughly 6,800 years.",
        "tags": ["solar-system", "citizen-science"],
    },
    {
        "original_name": "quasar_3c273_jet.png",
        "category": "quasar",
        "obs_code": "ALMA",
        "username": "amina_tulegenova",
        "confidence": Decimal("0.947"),
        "object_name": "Quasar 3C 273",
        "description": "Blazing active galactic nucleus launching a 200,000-light-year relativistic plasma jet visible across radio, optical, and X-ray bands.",
        "visual_features": ["blinding point-like core", "collimated relativistic jet", "faint host halo"],
        "fun_fact": "3C 273 was the first quasar ever identified in 1963 and shines about 4 trillion times brighter than our Sun.",
        "tags": ["radio-vlbi", "high-redshift", "x-ray-composite"],
    },
    {
        "original_name": "horsehead_barnard33_dust.png",
        "category": "cosmic_dust",
        "obs_code": "VLT",
        "username": "marcus_vance",
        "confidence": Decimal("0.969"),
        "object_name": "Horsehead Nebula (Barnard 33)",
        "description": "Dense silhouette of opaque dark interstellar dust sculpted against the glowing crimson hydrogen emission backdrop of IC 434.",
        "visual_features": ["opaque dark silhouette", "crimson H-alpha backdrop", "bright rim illumination"],
        "fun_fact": "Ultraviolet light from nearby star Sigma Orionis will gradually erode the Horsehead cloud over the next 5 million years.",
        "tags": ["star-forming", "infrared", "deep-field"],
    },
]

DEFAULT_NOTES: list[dict] = [
    {"obj": "Andromeda Galaxy (M31)", "username": "elena_rostova", "author_name": "Dr. Elena Rostova", "note_type": "verification", "content": "Confirmed M31 morphology and satellite dwarf galaxies M32 and M110 in the wide-field mosaic.", "is_verified": True},
    {"obj": "Andromeda Galaxy (M31)", "username": "marcus_vance", "author_name": "Prof. Marcus Vance", "note_type": "spectroscopy", "content": "Blueshift radial velocity measured at -301 km/s consistent with Local Group approach.", "is_verified": True},
    {"obj": "Carina Nebula — Cosmic Cliffs (NGC 3324)", "username": "priya_nair", "author_name": "Dr. Priya Nair", "note_type": "verification", "content": "NIRCam F090W/F444W composite clearly resolves embedded Herbig-Haro outflows along the ridge.", "is_verified": True},
    {"obj": "Messier 87* (M87*)", "username": "kenji_sato", "author_name": "Dr. Kenji Sato", "note_type": "spectroscopy", "content": "230 GHz linear polarization map aligns closely with magnetically arrested accretion disk models.", "is_verified": True},
    {"obj": "Crab Nebula (M1)", "username": "lukas_lindqvist", "author_name": "Lukas Lindqvist", "note_type": "comment", "content": "Recommended follow-up exposure in O III narrowband to track outer filament expansion velocity.", "is_verified": False},
    {"obj": "Crab Nebula (M1)", "username": "sofia_chen", "author_name": "Dr. Sofia Chen", "note_type": "verification", "content": "Chandra 0.5–7 keV image clearly traces the equatorial torus and polar jets around PSR B0531+21.", "is_verified": True},
    {"obj": "SMACS 0723 Galaxy Cluster Deep Field", "username": "astronomer", "author_name": "Dr. Aria Kovalenko", "note_type": "spectroscopy", "content": "NIRSpec multi-shutter spectroscopy confirms oxygen emission lines at z > 7.6 in lensed arc.", "is_verified": True},
    {"obj": "Pillars of Creation (Eagle Nebula M16)", "username": "priya_nair", "author_name": "Dr. Priya Nair", "note_type": "comment", "content": "Compare NIRCam pillar tips against 2014 HST WFC3 frames to quantify dust erosion over a decade.", "is_verified": False},
    {"obj": "Pleiades Open Cluster (M45)", "username": "lukas_lindqvist", "author_name": "Lukas Lindqvist", "note_type": "correction", "content": "Dust filaments are an unrelated interstellar cloud the cluster is passing through, not natal gas.", "is_verified": True},
    {"obj": "Saturn & Ring System", "username": "david_okafor", "author_name": "Dr. David Okafor", "note_type": "verification", "content": "Ring spoke features detected along the B-ring during equinox approach window.", "is_verified": True},
    {"obj": "Quasar 3C 273", "username": "amina_tulegenova", "author_name": "Dr. Amina Tulegenova", "note_type": "spectroscopy", "content": "Broad H-beta and Balmer continuum emission confirmed at cosmological redshift z = 0.158.", "is_verified": True},
    {"obj": "Horsehead Nebula (Barnard 33)", "username": "marcus_vance", "author_name": "Prof. Marcus Vance", "note_type": "comment", "content": "High-contrast silhouette ideal for calibrating mid-infrared extinction curves across Orion B.", "is_verified": False},
]


def get_session() -> Iterator[Session]:
    """FastAPI dependency that yields a session and always closes it."""
    with SessionLocal() as session:
        yield session


def wait_for_db(retries: int = 30, delay: float = 1.0) -> None:
    """Block until PostgreSQL accepts connections."""
    for attempt in range(1, retries + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            log.info("Database is ready (attempt %d)", attempt)
            return
        except OperationalError as exc:
            log.warning("Database not ready (attempt %d/%d): %s", attempt, retries, exc.orig)
        except Exception as exc:
            log.warning("Database check failed (attempt %d/%d): %s", attempt, retries, exc)
        time.sleep(delay)
    raise RuntimeError("Could not connect to the database")


def seed_database(session: Session) -> None:
    """Idempotently prepopulate every table with at least 10 meaningful records."""
    # 1. Categories (14)
    existing_slugs = set(session.scalars(select(Category.slug)).all())
    for cat in DEFAULT_CATEGORIES:
        if cat["slug"] not in existing_slugs:
            session.add(Category(**cat))
    session.flush()

    # 2. Observatories (10)
    existing_obs_codes = set(session.scalars(select(Observatory.code)).all())
    for obs in DEFAULT_OBSERVATORIES:
        if obs["code"] not in existing_obs_codes:
            session.add(Observatory(**obs))
    session.flush()
    obs_by_code = {o.code: o for o in session.scalars(select(Observatory)).all()}

    # 3. Users (10) + 1:1 AstronomerProfiles (10)
    existing_usernames = set(session.scalars(select(User.username)).all())
    for u_data in DEFAULT_USERS:
        if u_data["username"] not in existing_usernames:
            user = User(
                username=u_data["username"],
                email=u_data["email"],
                password_hash=SEED_PASSWORD_HASH,
                is_active=True,
            )
            session.add(user)
            session.flush()
            home_obs = obs_by_code.get(u_data["home_obs"])
            session.add(
                AstronomerProfile(
                    user_id=user.id,
                    full_name=u_data["full_name"],
                    affiliation=u_data["affiliation"],
                    specialization=u_data["specialization"],
                    bio=u_data["bio"],
                    home_observatory_id=home_obs.id if home_obs else None,
                    orcid=u_data["orcid"],
                )
            )
    session.flush()
    users_by_name = {u.username: u for u in session.scalars(select(User)).all()}

    # Ensure every existing user also has a 1:1 profile row
    profile_user_ids = set(session.scalars(select(AstronomerProfile.user_id)).all())
    for user in users_by_name.values():
        if user.id not in profile_user_ids:
            session.add(AstronomerProfile(user_id=user.id, full_name=user.username))
    session.flush()

    # 4. Tags (10)
    existing_tag_slugs = set(session.scalars(select(Tag.slug)).all())
    for tag_data in DEFAULT_TAGS:
        if tag_data["slug"] not in existing_tag_slugs:
            session.add(Tag(**tag_data))
    session.flush()
    tags_by_slug = {t.slug: t for t in session.scalars(select(Tag)).all()}

    # 5. Classifications (12) + M:N classification_tags (26+)
    existing_clf_names = set(session.scalars(select(Classification.object_name)).all())
    for clf_data in DEFAULT_CLASSIFICATIONS:
        if clf_data["object_name"] not in existing_clf_names:
            obs = obs_by_code.get(clf_data["obs_code"])
            creator = users_by_name.get(clf_data["username"])
            record = Classification(
                original_name=clf_data["original_name"],
                mime_type="image/png",
                image_size=len(SEED_PNG_BYTES),
                image_data=SEED_PNG_BYTES,
                category=clf_data["category"],
                observatory_id=obs.id if obs else None,
                created_by_user_id=creator.id if creator else None,
                confidence=clf_data["confidence"],
                object_name=clf_data["object_name"],
                description=clf_data["description"],
                visual_features=list(clf_data["visual_features"]),
                fun_fact=clf_data["fun_fact"],
                model_used="seed-catalog",
            )
            record.tags = [tags_by_slug[s] for s in clf_data["tags"] if s in tags_by_slug]
            session.add(record)
    session.flush()

    # Ensure seeded classifications upgraded from an older volume also get their tags + creator
    clfs_by_obj = {
        c.object_name: c
        for c in session.scalars(select(Classification)).all()
        if c.object_name
    }
    existing_tag_links = session.scalar(select(func.count()).select_from(classification_tags)) or 0
    if existing_tag_links < 10:
        for clf_data in DEFAULT_CLASSIFICATIONS:
            rec = clfs_by_obj.get(clf_data["object_name"])
            if rec is not None and not rec.tags:
                rec.tags = [tags_by_slug[s] for s in clf_data["tags"] if s in tags_by_slug]
                if rec.created_by_user_id is None:
                    creator = users_by_name.get(clf_data["username"])
                    rec.created_by_user_id = creator.id if creator else None
        session.flush()

    # 6. Observation Notes (12)
    existing_note_count = session.scalar(select(func.count(ObservationNote.id))) or 0
    if existing_note_count < len(DEFAULT_NOTES):
        existing_pairs = {
            (n.classification_id, n.content)
            for n in session.scalars(select(ObservationNote)).all()
        }
        for n_data in DEFAULT_NOTES:
            rec = clfs_by_obj.get(n_data["obj"])
            if rec is None:
                continue
            if (rec.id, n_data["content"]) in existing_pairs:
                continue
            author = users_by_name.get(n_data["username"])
            session.add(
                ObservationNote(
                    classification_id=rec.id,
                    author_user_id=author.id if author else None,
                    author_name=n_data["author_name"],
                    note_type=n_data["note_type"],
                    content=n_data["content"],
                    is_verified=n_data["is_verified"],
                )
            )
    session.commit()


def ensure_schema_and_seed() -> None:
    """Idempotently ensure all tables, columns, and reference seed records exist."""
    Base.metadata.create_all(bind=engine)

    # Seamless column migrations for legacy PostgreSQL volumes
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(
                text(
                    "ALTER TABLE classifications "
                    "ADD COLUMN IF NOT EXISTS observatory_id INTEGER "
                    "REFERENCES observatories(id) ON DELETE SET NULL"
                )
            )
            conn.execute(
                text(
                    "ALTER TABLE classifications "
                    "ADD COLUMN IF NOT EXISTS created_by_user_id INTEGER "
                    "REFERENCES users(id) ON DELETE SET NULL"
                )
            )
            conn.execute(
                text(
                    "ALTER TABLE observation_notes "
                    "ADD COLUMN IF NOT EXISTS author_user_id INTEGER "
                    "REFERENCES users(id) ON DELETE SET NULL"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_classifications_observatory_id "
                    "ON classifications (observatory_id)"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_classifications_created_by_user_id "
                    "ON classifications (created_by_user_id)"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS idx_observation_notes_author_user_id "
                    "ON observation_notes (author_user_id)"
                )
            )

    with SessionLocal() as session:
        seed_database(session)


def ping_db() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
