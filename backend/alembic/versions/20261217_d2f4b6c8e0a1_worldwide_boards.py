"""Company boards with roles open to people anywhere, from the same list of remote-hiring companies

Revision ID: d2f4b6c8e0a1
Revises: c1e3a5b7d9f2
Create Date: 2026-12-08 15:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d2f4b6c8e0a1"
down_revision: str | None = "c1e3a5b7d9f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The rest of the boards from the list used in b9d1f3a5c7e9 whose roles looked open worldwide.
# Each was read again through its public API on 2026-12-08 and kept only if at least one job's
# location said worldwide, anywhere, global, APAC or Asia, or just "Remote" with no country.
# Locations limited to the US, North America, Latin America, the UK or Europe don't count.
# 128 boards, about 845 such roles at the time. Boards already tracked are skipped.
BOARDS = [
    ("ashby", "0x", "0x"),
    ("ashby", "acorns", "Acorns"),
    ("ashby", "andromeda", "Andromeda Cluster"),
    ("ashby", "anglehealth", "Angle Health"),
    ("ashby", "answersnow", "AnswersNow"),
    ("ashby", "assured", "Assured"),
    ("ashby", "asteriai", "Asteri AI"),
    ("ashby", "atomic-financial", "Atomic Fi"),
    ("ashby", "ava-labs", "Ava Labs"),
    ("ashby", "buffer", "Buffer"),
    ("ashby", "built-robotics", "Built Robotics"),
    ("ashby", "canvas-medical", "Canvas Medical"),
    ("ashby", "centreforeffectivealtruism", "Centre for Effective Altruism"),
    ("ashby", "chilipiper", "Chili Piper"),
    ("ashby", "circuithub", "CircuitHub"),
    ("ashby", "clasp-group", "Clasp"),
    ("ashby", "classdojo", "ClassDojo"),
    ("ashby", "coefficientgiving", "Coefficient Giving"),
    ("ashby", "comity", "Comity"),
    ("ashby", "compound", "Compound Planning"),
    ("ashby", "coursecareers", "CourseCareers"),
    ("ashby", "coverbase", "Coverbase"),
    ("ashby", "deepnote", "Deepnote"),
    ("ashby", "double", "Double"),
    ("ashby", "doublezero", "DoubleZero"),
    ("ashby", "elicit", "Elicit"),
    ("ashby", "empirical-security", "Empirical Security"),
    ("ashby", "everops", "EverOps"),
    ("ashby", "factory", "Factory"),
    ("ashby", "finch", "Finch"),
    ("ashby", "flipper", "Flipper"),
    ("ashby", "flox", "Flox"),
    ("ashby", "focus", "Focus"),
    ("ashby", "geobrowser", "Geo Browser"),
    ("ashby", "givebutter", "Givebutter"),
    ("ashby", "gridunity", "GridUnity"),
    ("ashby", "gridverify", "Grid"),
    ("ashby", "handspring", "Handspring"),
    ("ashby", "haus", "Haus"),
    ("ashby", "hercules", "Hercules"),
    ("ashby", "honeydew", "Honeydew"),
    ("ashby", "humanly", "Humanly"),
    ("ashby", "hyperhug", "HyperHug"),
    ("ashby", "injective-labs", "Injective Labs"),
    ("ashby", "kin", "Kin Insurance"),
    ("ashby", "kit", "Kit"),
    ("ashby", "legionhealth", "Legion Health"),
    ("ashby", "mainstay", "Mainstay Labs"),
    ("ashby", "marcohire", "Marco"),
    ("ashby", "materialsecurity", "Material Security"),
    ("ashby", "mindly", "Mindly"),
    ("ashby", "miramace", "Mira Mace"),
    ("ashby", "monarchmoney", "Monarch Money"),
    ("ashby", "moxfive", "MOXFIVE"),
    ("ashby", "moxie", "Moxie"),
    ("ashby", "mui", "MUI"),
    ("ashby", "nestveterinary", "Nest Veterinary"),
    ("ashby", "nethermind", "Nethermind"),
    ("ashby", "omafertility", "Oma Fertility"),
    ("ashby", "oscilar", "Oscilar"),
    ("ashby", "overflow", "Overflow"),
    ("ashby", "parkade", "Parkade"),
    ("ashby", "payabli", "Payabli"),
    ("ashby", "people-data-labs", "People Data Labs"),
    ("ashby", "plantingspace", "PlantingSpace"),
    ("ashby", "playlab", "Playlab"),
    ("ashby", "prefect", "Prefect"),
    ("ashby", "prospyr", "Prospyr"),
    ("ashby", "protege", "Protege"),
    ("ashby", "reacher", "Reacher"),
    ("ashby", "remo", "Remo Health"),
    ("ashby", "rerun", "Rerun"),
    ("ashby", "revenuecat", "RevenueCat"),
    ("ashby", "roboflow", "Roboflow"),
    ("ashby", "runway-ml", "Runway"),
    ("ashby", "rwazi", "Rwazi"),
    ("ashby", "safelease", "SafeLease"),
    ("ashby", "second-front-systems", "Second Front Systems"),
    ("ashby", "sewer-ai", "SewerAI"),
    ("ashby", "somethings", "Somethings"),
    ("ashby", "southgeeks", "South Geeks"),
    ("ashby", "summerhealth", "Summer Health"),
    ("ashby", "syndica", "Syndica"),
    ("ashby", "teleskope", "Teleskope"),
    ("ashby", "tonicai", "Tonic AI"),
    ("ashby", "trust-wallet", "Trust Wallet"),
    ("ashby", "turquoise-health", "Turquoise"),
    ("ashby", "unicourt", "UniCourt"),
    ("ashby", "unstructured", "Unstructured"),
    ("ashby", "victorious", "Victorious"),
    ("ashby", "vio", "Vio"),
    ("ashby", "virahealth", "Vira Health"),
    ("ashby", "virtahealth", "Virta Health"),
    ("ashby", "vitvio", "VitVio"),
    ("ashby", "vlogic", "VLogic"),
    ("ashby", "voxel", "Voxel"),
    ("ashby", "wellth", "Wellth"),
    ("ashby", "windranger", "Windranger Labs"),
    ("ashby", "withwisdom", "Wisdom"),
    ("ashby", "xbowcareers", "XBOW"),
    ("ashby", "yendo", "Yendo"),
    ("ashby", "zeely", "Zeely Inc."),
    ("greenhouse", "akuity", "Akuity"),
    ("greenhouse", "applytoaktos", "Aktos"),
    ("greenhouse", "aurosglobal", "Auros"),
    ("greenhouse", "firstprinciples", "FirstPrinciples"),
    ("greenhouse", "flex", "Flex"),
    ("greenhouse", "iftother", "Institute of Free Technology"),
    ("greenhouse", "koboldmetals", "KoBold Metals"),
    ("greenhouse", "leolabsinc", "LeoLabs"),
    ("greenhouse", "levanta", "Levanta"),
    ("greenhouse", "logos", "Logos"),
    ("greenhouse", "mercyforanimals", "Mercy For Animals"),
    ("greenhouse", "mesh", "Mesh"),
    ("greenhouse", "osmosis", "Osmosis"),
    ("greenhouse", "remotepeople", "Remote People"),
    ("greenhouse", "signifyd95", "Signifyd"),
    ("greenhouse", "wayvia", "Wayvia"),
    ("lever", "90seconds", "90 Seconds"),
    ("lever", "distru", "Distru"),
    ("lever", "emilabs", "Emi Labs"),
    ("lever", "futureof-life", "Future of Life Organizations"),
    ("lever", "jito", "Jito Foundation"),
    ("lever", "mangolanguage", "Mango Languages"),
    ("lever", "metabase", "Metabase"),
    ("lever", "sofarsounds", "Sofar Sounds"),
    ("lever", "vrchat", "VRChat"),
    ("lever", "wra-ca", "WRA, Inc."),
]


def upgrade() -> None:
    for provider, token, company in BOARDS:
        op.execute(
            sa.text(
                "INSERT INTO company_boards (id, provider, token, company, enabled, job_count, "
                "last_error, created_at, updated_at) "
                "VALUES (gen_random_uuid(), :provider, :token, :company, true, 0, '', now(), now()) "
                "ON CONFLICT (provider, token) DO NOTHING"
            ).bindparams(provider=provider, token=token, company=company)
        )


def downgrade() -> None:
    for provider, token, _ in BOARDS:
        op.execute(
            sa.text("DELETE FROM company_boards WHERE provider = :p AND token = :t").bindparams(
                p=provider, t=token
            )
        )
