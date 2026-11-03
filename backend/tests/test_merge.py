from app.schemas.profile import Bullet, Experience, ProfileFacts, Project
from app.services.resume.merge import merge_facts


def test_merges_duplicates_across_resumes() -> None:
    frontend = ProfileFacts(
        skills=["React", "TypeScript"],
        projects=[
            Project(
                name="Campus Connect",
                tech=["React"],
                bullets=[Bullet(text="Real-time chat for 500+ students")],
            )
        ],
        experience=[Experience(company="Acme Labs", title="Intern", start="May 2025")],
    )
    backend = ProfileFacts(
        skills=["react", "FastAPI"],
        projects=[
            Project(
                name="campus connect",
                link="https://github.com/x/cc",
                tech=["Node.js"],
                bullets=[
                    Bullet(text="Real-time  chat for 500+ students"),
                    Bullet(text="Deployed on AWS"),
                ],
            )
        ],
        experience=[Experience(company="ACME Labs", title="Intern", end="Jul 2025")],
    )
    merged = merge_facts(merge_facts(ProfileFacts(), frontend), backend)
    assert merged.skills == ["React", "TypeScript", "FastAPI"]
    assert len(merged.projects) == 1
    project = merged.projects[0]
    assert project.link == "https://github.com/x/cc"  # filled from the second resume
    assert project.tech == ["React", "Node.js"]
    assert [b.text for b in project.bullets] == [
        "Real-time chat for 500+ students",
        "Deployed on AWS",
    ]
    assert all(b.id for b in project.bullets) and project.id
    assert len(merged.experience) == 1
    assert (merged.experience[0].start, merged.experience[0].end) == ("May 2025", "Jul 2025")


def test_existing_ids_are_kept() -> None:
    first = merge_facts(ProfileFacts(), ProfileFacts(achievements=[Bullet(text="Won hackathon")]))
    again = merge_facts(first, ProfileFacts(achievements=[Bullet(text="won hackathon!")]))
    assert again.achievements == first.achievements
