from datetime import datetime, timedelta, timezone
import uuid
from flask import current_app
from app.extensions import db
from app.models import (
    User,
    StudentProfile,
    Organization,
    Category,
    Community,
    CommunityMember,
    Event,
    EventRegistration,
    Attendance,
    Contribution,
    Certificate,
    Notification,
)
from app.services.qr_service import generate_event_qr


def seed_database(force: bool = False) -> None:
    """Populate realistic initial demo data if database is empty."""
    if not force and User.query.first() is not None:
        return

    now = datetime.now(timezone.utc)

    # 1. Admin Account (must be configured via environment/config)
    admin_email = current_app.config.get("ADMIN_EMAIL", "admin@campussync.edu")
    admin_password = current_app.config.get("ADMIN_PASSWORD")
    if not admin_password:
        raise RuntimeError("ADMIN_PASSWORD must be configured before seeding the admin account.")
    admin = User(
        email=admin_email,
        full_name="Dr. Elena Vance",
        role="admin",
        is_active=True,
    )
    admin.set_password(admin_password)
    db.session.add(admin)

    # 2. Categories
    categories_data = [
        ("Technology & AI", "tech-ai", "bi-cpu", "#4F46E5", "Hackathons, coding bootcamps, AI & cloud workshops"),
        ("Cultural & Arts", "cultural-arts", "bi-palette", "#EC4899", "Music, drama, fine arts, and campus festivals"),
        ("Sports & Wellness", "sports-wellness", "bi-trophy", "#10B981", "Tournaments, athletics, yoga, and fitness clubs"),
        ("Entrepreneurship", "entrepreneurship", "bi-rocket-takeoff", "#F59E0B", "Startup pitch nights, E-Cell, and leadership"),
        ("Social Impact", "social-impact", "bi-globe-americas", "#0EA5E9", "Volunteering, sustainability, and NSS initiatives"),
        ("Design & Media", "design-media", "bi-bezier2", "#8B5CF6", "UI/UX, photography, film, and digital storytelling"),
    ]
    categories = {}
    for name, slug, icon, color, desc in categories_data:
        cat = Category(name=name, slug=slug, icon=icon, color=color, description=desc)
        db.session.add(cat)
        categories[slug] = cat

    db.session.flush()

    # 3. Organization Accounts
    orgs_seed = [
        {
            "email": "acm@campussync.edu",
            "full_name": "Marcus Chen",
            "org_name": "ACM Student Chapter",
            "org_type": "Technical Society",
            "tagline": "Advancing Computing as a Science & Profession",
            "desc": "The premier computing society hosting hackathons, competitive programming contests, and AI research talks.",
            "advisor": "Prof. Alan Turing-Hall",
            "verified": True,
        },
        {
            "email": "ecell@campussync.edu",
            "full_name": "Priya Nair",
            "org_name": "Campus E-Cell & Founders Lab",
            "org_type": "Entrepreneurship Cell",
            "tagline": "Igniting Student Startups & Innovation",
            "desc": "Connecting student founders with mentors, venture capitalists, and product-building workshops.",
            "advisor": "Dr. Sarah Jenkins",
            "verified": True,
        },
        {
            "email": "auroradesign@campussync.edu",
            "full_name": "Liam O'Connor",
            "org_name": "Aurora Design Collective",
            "org_type": "Creative Club",
            "tagline": "Crafting Digital Experiences & Visual Culture",
            "desc": "A vibrant community for UI/UX designers, motion artists, and campus photographers.",
            "advisor": "Prof. Maya Lin",
            "verified": True,
        },
    ]

    orgs = {}
    for item in orgs_seed:
        u = User(email=item["email"], full_name=item["full_name"], role="organization", is_active=True)
        u.set_password("Org@12345")
        db.session.add(u)
        db.session.flush()
        org = Organization(
            user_id=u.id,
            name=item["org_name"],
            org_type=item["org_type"],
            tagline=item["tagline"],
            description=item["desc"],
            contact_email=item["email"],
            faculty_advisor=item["advisor"],
            is_verified=item["verified"],
            verified_at=now if item["verified"] else None,
        )
        db.session.add(org)
        db.session.flush()
        orgs[item["email"]] = org

    # 4. Student Accounts
    students_seed = [
        {
            "email": "aarav.sharma@campussync.edu",
            "full_name": "Aarav Sharma",
            "sid": "CS2026-0142",
            "dept": "Computer Science & Engineering",
            "year": "3rd Year",
            "grad": 2027,
            "skills": "Python, Flask, Machine Learning, UI/UX, Leadership",
            "interests": "Hackathons, AI Systems, Open Source, Product Design",
            "bio": "Full-stack builder and AI enthusiast leading campus developer initiatives and mentoring freshmen.",
            "slug": "aarav-sharma",
        },
        {
            "email": "sophia.martinez@campussync.edu",
            "full_name": "Sophia Martinez",
            "sid": "DS2026-0289",
            "dept": "Design & Human-Computer Interaction",
            "year": "2nd Year",
            "grad": 2028,
            "skills": "Figma, Design Systems, Frontend, Storytelling",
            "interests": "Design Thinking, Campus Media, Entrepreneurship",
            "bio": "Product designer passionate about accessible interfaces and student community experiences.",
            "slug": "sophia-martinez",
        },
        {
            "email": "noah.patel@campussync.edu",
            "full_name": "Noah Patel",
            "sid": "EC2026-0311",
            "dept": "Electronics & Robotics",
            "year": "4th Year",
            "grad": 2026,
            "skills": "Embedded Systems, ROS2, C++, Team Management",
            "interests": "Robotics, Startups, Volunteering",
            "bio": "Robotics team captain and volunteer coordinator focused on impactful campus tech.",
            "slug": "noah-patel",
        },
    ]

    students = []
    for st in students_seed:
        u = User(email=st["email"], full_name=st["full_name"], role="student", is_active=True)
        u.set_password("Student@123")
        db.session.add(u)
        db.session.flush()
        prof = StudentProfile(
            user_id=u.id,
            student_id_number=st["sid"],
            college_name="CampusSync Institute of Technology",
            department=st["dept"],
            year_of_study=st["year"],
            graduation_year=st["grad"],
            phone="+1 (555) 234-8910",
            bio=st["bio"],
            skills=st["skills"],
            interests=st["interests"],
            linkedin_url=f"https://linkedin.com/in/{st['slug']}",
            github_url=f"https://github.com/{st['slug']}",
            portfolio_slug=st["slug"],
        )
        db.session.add(prof)
        students.append(u)

    db.session.flush()

    # 5. Communities
    communities_seed = [
        (
            orgs["acm@campussync.edu"],
            categories["tech-ai"],
            "AI & Systems Guild",
            "ai-systems-guild",
            "Weekly paper reading groups, LLM hack nights, and distributed systems labs.",
        ),
        (
            orgs["ecell@campussync.edu"],
            categories["entrepreneurship"],
            "Founders & Builders Circle",
            "founders-builders-circle",
            "Zero-to-one product sprints, pitch rehearsals, and founder fireside chats.",
        ),
        (
            orgs["auroradesign@campussync.edu"],
            categories["design-media"],
            "Pixel & Motion Studio",
            "pixel-motion-studio",
            "Critique sessions, brand identity workshops, and campus photography walks.",
        ),
        (
            orgs["acm@campussync.edu"],
            categories["social-impact"],
            "Tech for Good Initiative",
            "tech-for-good",
            "Building civic-tech tools and running digital literacy drives for local schools.",
        ),
    ]
    communities = []
    for org, cat, name, slug, desc in communities_seed:
        c = Community(
            organization_id=org.id,
            category_id=cat.id,
            name=name,
            slug=slug,
            description=desc,
            is_active=True,
        )
        db.session.add(c)
        communities.append(c)

    db.session.flush()

    # Join students to communities
    for st in students:
        db.session.add(CommunityMember(community_id=communities[0].id, user_id=st.id))
    db.session.add(CommunityMember(community_id=communities[1].id, user_id=students[0].id))
    db.session.add(CommunityMember(community_id=communities[2].id, user_id=students[1].id))

    # 6. Events (Upcoming + Completed)
    events_seed = [
        {
            "org": orgs["acm@campussync.edu"],
            "comm": communities[0],
            "cat": categories["tech-ai"],
            "title": "CampusSync AI Hackathon 2026",
            "slug": "campussync-ai-hackathon-2026",
            "desc": "A 24-hour flagship hackathon where student teams build real-world AI solutions for campus sustainability, learning, and accessibility. Mentorship from industry engineers, meals, and cloud credits provided.",
            "venue": "Innovation Center, Main Auditorium",
            "event_date": now + timedelta(days=6),
            "end_date": now + timedelta(days=7),
            "deadline": now + timedelta(days=5),
            "max_p": 150,
            "status": "upcoming",
            "qr_active": True,
            "pts": 50,
            "approval": False,
        },
        {
            "org": orgs["ecell@campussync.edu"],
            "comm": communities[1],
            "cat": categories["entrepreneurship"],
            "title": "Zero-to-One Startup Pitch Night",
            "slug": "zero-to-one-startup-pitch-night",
            "desc": "Present your startup MVP to a panel of angel investors and alumni founders. Top 3 teams receive seed micro-grants and incubation seats.",
            "venue": "Founders Hub, Hall B",
            "event_date": now + timedelta(days=11),
            "end_date": now + timedelta(days=11, hours=3),
            "deadline": now + timedelta(days=9),
            "max_p": 80,
            "status": "upcoming",
            "qr_active": False,
            "pts": 35,
            "approval": True,
        },
        {
            "org": orgs["auroradesign@campussync.edu"],
            "comm": communities[2],
            "cat": categories["design-media"],
            "title": "Linear-Grade UI/UX Systems Workshop",
            "slug": "linear-grade-ui-ux-systems-workshop",
            "desc": "Hands-on masterclass on modern SaaS typography, micro-interactions, token architecture, and responsive design systems in Figma.",
            "venue": "Design Studio 302",
            "event_date": now + timedelta(days=3),
            "end_date": now + timedelta(days=3, hours=3),
            "deadline": now + timedelta(days=2),
            "max_p": 60,
            "status": "upcoming",
            "qr_active": True,
            "pts": 30,
            "approval": False,
        },
        {
            "org": orgs["acm@campussync.edu"],
            "comm": communities[3],
            "cat": categories["social-impact"],
            "title": "Campus Green Tech & Sustainability Sprint",
            "slug": "campus-green-tech-sustainability-sprint",
            "desc": "Collaborative volunteer sprint building IoT energy trackers and organizing campus e-waste recycling drives.",
            "venue": "Eco Pavilion & MakerSpace",
            "event_date": now - timedelta(days=10),
            "end_date": now - timedelta(days=10) + timedelta(hours=5),
            "deadline": now - timedelta(days=12),
            "max_p": 100,
            "status": "completed",
            "qr_active": False,
            "pts": 40,
            "approval": False,
        },
        {
            "org": orgs["ecell@campussync.edu"],
            "comm": communities[1],
            "cat": categories["entrepreneurship"],
            "title": "Product Strategy & Growth Bootcamp",
            "slug": "product-strategy-growth-bootcamp",
            "desc": "Intensive weekend bootcamp covering user discovery, metrics, and go-to-market playbooks for student builders.",
            "venue": "Seminar Hall A",
            "event_date": now - timedelta(days=24),
            "end_date": now - timedelta(days=24) + timedelta(hours=4),
            "deadline": now - timedelta(days=26),
            "max_p": 90,
            "status": "completed",
            "qr_active": False,
            "pts": 30,
            "approval": False,
        },
    ]

    events = []
    for item in events_seed:
        ev = Event(
            organization_id=item["org"].id,
            community_id=item["comm"].id,
            category_id=item["cat"].id,
            title=item["title"],
            slug=item["slug"],
            description=item["desc"],
            venue=item["venue"],
            event_date=item["event_date"],
            end_date=item["end_date"],
            registration_deadline=item["deadline"],
            max_participants=item["max_p"],
            is_registration_open=(item["status"] == "upcoming"),
            requires_approval=item["approval"],
            status=item["status"],
            qr_token=uuid.uuid4().hex,
            qr_active=item["qr_active"],
            points_value=item["pts"],
        )
        db.session.add(ev)
        events.append(ev)

    db.session.flush()

    # Generate QR images for events
    for ev in events:
        try:
            generate_event_qr(ev)
        except Exception:
            pass

    # 7. Registrations, Attendance, Contributions, Certificates for Demo Students
    # Upcoming event registrations
    db.session.add(EventRegistration(event_id=events[0].id, user_id=students[0].id, status="approved"))
    db.session.add(EventRegistration(event_id=events[0].id, user_id=students[1].id, status="approved"))
    db.session.add(EventRegistration(event_id=events[1].id, user_id=students[0].id, status="pending"))
    db.session.add(EventRegistration(event_id=events[2].id, user_id=students[0].id, status="approved"))

    # Completed events: Registrations + Attendance + Contributions + Certificates
    for idx, completed_ev in enumerate([events[3], events[4]]):
        for st_idx, st in enumerate(students):
            if st_idx == 2 and idx == 1:
                continue
            db.session.add(
                EventRegistration(
                    event_id=completed_ev.id,
                    user_id=st.id,
                    status="approved",
                    registered_at=completed_ev.event_date - timedelta(days=3),
                )
            )
            db.session.add(
                Attendance(
                    event_id=completed_ev.id,
                    user_id=st.id,
                    marked_by_id=completed_ev.organization.user_id,
                    method="qr_code" if st_idx == 0 else "manual",
                    status="present",
                    verified_at=completed_ev.event_date + timedelta(hours=1),
                )
            )
            db.session.add(
                Contribution(
                    user_id=st.id,
                    organization_id=completed_ev.organization_id,
                    event_id=completed_ev.id,
                    recorded_by_id=completed_ev.organization.user_id,
                    contribution_type="participation",
                    title=f"Verified Participation: {completed_ev.title}",
                    description="Attended and completed event activities.",
                    points=completed_ev.points_value,
                    awarded_at=completed_ev.event_date + timedelta(hours=2),
                )
            )
            cert_code = f"CS-2026-{completed_ev.id:02d}{st.id:03d}{uuid.uuid4().hex[:4].upper()}"
            db.session.add(
                Certificate(
                    certificate_code=cert_code,
                    user_id=st.id,
                    event_id=completed_ev.id,
                    organization_id=completed_ev.organization_id,
                    title="Certificate of Participation",
                    recipient_name=st.full_name,
                    event_name=completed_ev.title,
                    organization_name=completed_ev.organization.name,
                    authorized_signatory=completed_ev.organization.user.full_name,
                    issue_date=completed_ev.event_date + timedelta(days=1),
                )
            )

    # Extra winning & volunteer contributions for rich leaderboard
    db.session.add(
        Contribution(
            user_id=students[0].id,
            organization_id=orgs["acm@campussync.edu"].id,
            event_id=events[3].id,
            recorded_by_id=orgs["acm@campussync.edu"].user_id,
            contribution_type="winning",
            title="1st Place — Best Sustainability Prototype",
            description="Built an automated campus smart-grid monitor.",
            points=100,
            awarded_at=now - timedelta(days=9),
        )
    )
    db.session.add(
        Contribution(
            user_id=students[1].id,
            organization_id=orgs["auroradesign@campussync.edu"].id,
            event_id=None,
            recorded_by_id=orgs["auroradesign@campussync.edu"].user_id,
            contribution_type="volunteer",
            title="Design Lead Volunteer for Orientation Week",
            description="Created signage, digital schedules, and welcome kits.",
            points=55,
            awarded_at=now - timedelta(days=15),
        )
    )

    # 8. Notifications
    db.session.add(
        Notification(
            user_id=students[0].id,
            title="Certificate Ready!",
            message="Your verified certificate for Campus Green Tech & Sustainability Sprint is ready to download.",
            category="certificate",
            link="/student/certificates",
        )
    )
    db.session.add(
        Notification(
            user_id=students[0].id,
            title="+100 Contribution Points Awarded",
            message="ACM Student Chapter awarded you 100 points for 1st Place — Best Sustainability Prototype.",
            category="points",
            link="/student/achievements",
        )
    )

    db.session.commit()
