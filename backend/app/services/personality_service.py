"""Personality Assessment Engine: 8 non-clinical Likert assessments with reverse scoring and 0-100 trait normalization."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from fastapi import HTTPException, status

from app.core.database import get_database
from app.schemas.common import PERSONALITY_ASSESSMENT_TYPES
from app.schemas.personality import (
    PersonalityItemPublic,
    PersonalityProfileResponse,
    PersonalitySessionResponse,
    SavePersonalityResponseRequest,
    TraitScoreDetail,
)
from app.services.audit_service import create_notification

NON_CLINICAL_DISCLAIMER = (
    "Self-Assessment Notice: These results reflect self-reported behavioral tendencies and preferences. "
    "They are intended purely for personal reflection, learning, and workplace communication insights—"
    "not as a medical diagnosis, clinical assessment, or definitive psychological evaluation."
)

# Balanced Likert statement banks (10 items per assessment, mixing forward & reverse-scored items)
PERSONALITY_BANKS: Dict[str, List[Dict[str, Any]]] = {
    "big_five": [
        {"item_id": "bf_1", "trait": "Openness", "reverse": False, "statement": "I enjoy exploring unfamiliar ideas, theories, or unconventional methods."},
        {"item_id": "bf_2", "trait": "Openness", "reverse": True, "statement": "I prefer sticking strictly to routine procedures rather than trying novel approaches."},
        {"item_id": "bf_3", "trait": "Conscientiousness", "reverse": False, "statement": "I plan my work systematically and follow through on commitments ahead of deadlines."},
        {"item_id": "bf_4", "trait": "Conscientiousness", "reverse": True, "statement": "I often leave tasks half-finished or misplace important details when busy."},
        {"item_id": "bf_5", "trait": "Extraversion", "reverse": False, "statement": "I feel energized when collaborating actively in group discussions and meetings."},
        {"item_id": "bf_6", "trait": "Extraversion", "reverse": True, "statement": "I prefer working quietly on my own and find prolonged social interaction draining."},
        {"item_id": "bf_7", "trait": "Agreeableness", "reverse": False, "statement": "I make a conscious effort to understand others' perspectives during disagreements."},
        {"item_id": "bf_8", "trait": "Agreeableness", "reverse": True, "statement": "I tend to prioritize winning an argument over maintaining harmony in a group."},
        {"item_id": "bf_9", "trait": "Neuroticism", "reverse": False, "statement": "I frequently feel anxious or overwhelmed when facing unexpected setbacks."},
        {"item_id": "bf_10", "trait": "Neuroticism", "reverse": True, "statement": "I stay calm and emotionally steady even under tight pressure or criticism."},
        {"item_id": "bf_11", "trait": "Openness", "reverse": False, "statement": "I enjoy connecting philosophical ideas or creative concepts from fields outside my main routine."},
        {"item_id": "bf_12", "trait": "Conscientiousness", "reverse": False, "statement": "I verify quality details carefully before considering an important deliverable complete."},
    ],
    "work_style": [
        {"item_id": "ws_1", "trait": "Autonomy", "reverse": False, "statement": "I perform best when given clear outcomes and the freedom to choose my own execution path."},
        {"item_id": "ws_2", "trait": "Autonomy", "reverse": True, "statement": "I prefer receiving step-by-step check-ins before making minor task decisions."},
        {"item_id": "ws_3", "trait": "Structure", "reverse": False, "statement": "I keep detailed checklists, milestones, and documented workflows for every project."},
        {"item_id": "ws_4", "trait": "Structure", "reverse": True, "statement": "I prefer spontaneous, fluid schedules over predefined project plans."},
        {"item_id": "ws_5", "trait": "Pace", "reverse": False, "statement": "I thrive in fast-moving environments where priorities evolve rapidly."},
        {"item_id": "ws_6", "trait": "Pace", "reverse": True, "statement": "I produce higher quality work when timelines allow deliberate, unhurried iteration."},
        {"item_id": "ws_7", "trait": "Deep Focus", "reverse": False, "statement": "I enjoy spending long uninterrupted blocks solving a single complex technical problem."},
        {"item_id": "ws_8", "trait": "Deep Focus", "reverse": True, "statement": "I prefer switching frequently between short, varied tasks throughout the day."},
        {"item_id": "ws_9", "trait": "Adaptability", "reverse": False, "statement": "I adjust quickly when project scope or constraints change mid-sprint."},
        {"item_id": "ws_10", "trait": "Adaptability", "reverse": True, "statement": "Sudden changes to an established plan usually disrupt my momentum significantly."},
        {"item_id": "ws_11", "trait": "Autonomy", "reverse": False, "statement": "I proactively resolve workflow blockers independently before escalating to managers."},
        {"item_id": "ws_12", "trait": "Deep Focus", "reverse": False, "statement": "I mute notifications and batch communications to protect uninterrupted problem-solving time."},
    ],
    "leadership_style": [
        {"item_id": "ls_1", "trait": "Visionary", "reverse": False, "statement": "I naturally frame tasks around long-term purpose and future possibilities."},
        {"item_id": "ls_2", "trait": "Visionary", "reverse": True, "statement": "I focus almost exclusively on immediate deliverables rather than broader direction."},
        {"item_id": "ls_3", "trait": "Coaching", "reverse": False, "statement": "I invest time helping teammates grow their strengths through constructive feedback."},
        {"item_id": "ls_4", "trait": "Coaching", "reverse": True, "statement": "I usually fix mistakes myself rather than walking colleagues through how to solve them."},
        {"item_id": "ls_5", "trait": "Democratic", "reverse": False, "statement": "I actively invite diverse viewpoints before finalizing group decisions."},
        {"item_id": "ls_6", "trait": "Democratic", "reverse": True, "statement": "Consulting too many stakeholders slows execution without adding proportional value."},
        {"item_id": "ls_7", "trait": "Analytical", "reverse": False, "statement": "I rely on verifiable metrics and risk scenarios when guiding a team."},
        {"item_id": "ls_8", "trait": "Analytical", "reverse": True, "statement": "I prefer relying on gut instinct over spreadsheets when setting team direction."},
        {"item_id": "ls_9", "trait": "Decisive", "reverse": False, "statement": "When time is limited, I comfortably take ownership of tough calls."},
        {"item_id": "ls_10", "trait": "Decisive", "reverse": True, "statement": "I tend to delay final choices until every possible ambiguity is eliminated."},
        {"item_id": "ls_11", "trait": "Coaching", "reverse": False, "statement": "I tailor delegation to stretch teammates into higher-responsibility roles."},
        {"item_id": "ls_12", "trait": "Visionary", "reverse": False, "statement": "I inspire alignment during uncertainty by articulating why our work matters long term."},
    ],
    "communication_style": [
        {"item_id": "cs_1", "trait": "Assertiveness", "reverse": False, "statement": "I state my views and boundaries directly even when addressing senior stakeholders."},
        {"item_id": "cs_2", "trait": "Assertiveness", "reverse": True, "statement": "I often hold back disagreement in meetings to avoid uncomfortable tension."},
        {"item_id": "cs_3", "trait": "Active Listening", "reverse": False, "statement": "I summarize what others said to confirm mutual understanding before responding."},
        {"item_id": "cs_4", "trait": "Active Listening", "reverse": True, "statement": "While others speak, I am mostly formulating my counter-argument."},
        {"item_id": "cs_5", "trait": "Clarity", "reverse": False, "statement": "I structure written updates concisely with clear action items and context."},
        {"item_id": "cs_6", "trait": "Clarity", "reverse": True, "statement": "People sometimes ask me to clarify what I meant in emails or messages."},
        {"item_id": "cs_7", "trait": "Diplomacy", "reverse": False, "statement": "I tailor sensitive feedback so the recipient feels respected and supported."},
        {"item_id": "cs_8", "trait": "Diplomacy", "reverse": True, "statement": "I deliver blunt critiques regardless of how they might land emotionally."},
        {"item_id": "cs_9", "trait": "Expressiveness", "reverse": False, "statement": "I use enthusiasm and storytelling to keep listeners engaged."},
        {"item_id": "cs_10", "trait": "Expressiveness", "reverse": True, "statement": "My communication style is strictly matter-of-fact with minimal personal warmth."},
        {"item_id": "cs_11", "trait": "Clarity", "reverse": False, "statement": "I distill complex technical trade-offs into crisp plain-language takeaways for non-specialists."},
        {"item_id": "cs_12", "trait": "Active Listening", "reverse": False, "statement": "I ask open clarifying questions before reacting to unexpected feedback."},
    ],
    "decision_making": [
        {"item_id": "dm_1", "trait": "Analytical", "reverse": False, "statement": "I compare pros, cons, and trade-offs systematically before committing."},
        {"item_id": "dm_2", "trait": "Analytical", "reverse": True, "statement": "I rarely spend time documenting decision criteria before choosing."},
        {"item_id": "dm_3", "trait": "Intuitive", "reverse": False, "statement": "I trust pattern recognition from past experience when data is incomplete."},
        {"item_id": "dm_4", "trait": "Intuitive", "reverse": True, "statement": "I feel uncomfortable acting unless every decision step has explicit quantitative proof."},
        {"item_id": "dm_5", "trait": "Collaborative", "reverse": False, "statement": "I test my assumptions with peers before making consequential changes."},
        {"item_id": "dm_6", "trait": "Collaborative", "reverse": True, "statement": "I strongly prefer making decisions independently without group debate."},
        {"item_id": "dm_7", "trait": "Decisive", "reverse": False, "statement": "Once a choice is made, I commit fully rather than second-guessing."},
        {"item_id": "dm_8", "trait": "Decisive", "reverse": True, "statement": "I frequently revisit finalized decisions wondering about alternative paths."},
        {"item_id": "dm_9", "trait": "Risk Tolerance", "reverse": False, "statement": "I am comfortable taking calculated bets with high upside and some uncertainty."},
        {"item_id": "dm_10", "trait": "Risk Tolerance", "reverse": True, "statement": "I strongly favor predictable, low-variance options over ambitious experiments."},
        {"item_id": "dm_11", "trait": "Analytical", "reverse": False, "statement": "I define clear success criteria and fallback triggers before committing to major options."},
        {"item_id": "dm_12", "trait": "Collaborative", "reverse": False, "statement": "I actively invite someone with opposing assumptions to stress-test my preferred choice."},
    ],
    "emotional_intelligence": [
        {"item_id": "ei_1", "trait": "Self-Awareness", "reverse": False, "statement": "I quickly recognize how my mood is influencing my judgment in real time."},
        {"item_id": "ei_2", "trait": "Self-Awareness", "reverse": True, "statement": "I only realize I was stressed or frustrated hours after an interaction ended."},
        {"item_id": "ei_3", "trait": "Self-Regulation", "reverse": False, "statement": "I pause before reacting when provoked or given unfair criticism."},
        {"item_id": "ei_4", "trait": "Self-Regulation", "reverse": True, "statement": "My immediate frustration often shows in my tone before I can calm down."},
        {"item_id": "ei_5", "trait": "Empathy", "reverse": False, "statement": "I pick up accurately on unspoken concerns and emotional cues in others."},
        {"item_id": "ei_6", "trait": "Empathy", "reverse": True, "statement": "I find it difficult to understand why colleagues react emotionally to logical feedback."},
        {"item_id": "ei_7", "trait": "Motivation", "reverse": False, "statement": "I maintain steady drive toward meaningful goals despite slow progress."},
        {"item_id": "ei_8", "trait": "Motivation", "reverse": True, "statement": "I lose enthusiasm quickly without frequent external recognition."},
        {"item_id": "ei_9", "trait": "Social Skills", "reverse": False, "statement": "I build rapport easily across different personalities and backgrounds."},
        {"item_id": "ei_10", "trait": "Social Skills", "reverse": True, "statement": "Navigating interpersonal friction in groups feels awkward and daunting to me."},
        {"item_id": "ei_11", "trait": "Empathy", "reverse": False, "statement": "I notice when a normally engaged peer turns quiet and check in thoughtfully."},
        {"item_id": "ei_12", "trait": "Self-Regulation", "reverse": False, "statement": "I keep discussions constructive even when stakes are high and others become tense."},
    ],
    "career_interest": [
        {"item_id": "ci_1", "trait": "Investigative", "reverse": False, "statement": "I enjoy researching root causes, analyzing data, and testing hypotheses."},
        {"item_id": "ci_2", "trait": "Investigative", "reverse": True, "statement": "Deep analytical investigation feels tedious compared to hands-on execution."},
        {"item_id": "ci_3", "trait": "Artistic", "reverse": False, "statement": "I am drawn to creative design, storytelling, or original visual problem-solving."},
        {"item_id": "ci_4", "trait": "Social", "reverse": False, "statement": "Roles centered on mentoring, teaching, or helping individuals thrive appeal strongly to me."},
        {"item_id": "ci_5", "trait": "Enterprising", "reverse": False, "statement": "I enjoy pitching initiatives, leading ventures, and persuading decision-makers."},
        {"item_id": "ci_6", "trait": "Enterprising", "reverse": True, "statement": "Negotiation and commercial persuasion are activities I actively prefer to avoid."},
        {"item_id": "ci_7", "trait": "Conventional", "reverse": False, "statement": "I appreciate organizing systems, audits, budgets, or compliance workflows cleanly."},
        {"item_id": "ci_8", "trait": "Conventional", "reverse": True, "statement": "Routine administrative structure quickly makes me feel constrained."},
        {"item_id": "ci_9", "trait": "Realistic", "reverse": False, "statement": "I like building tangible tools, hardware, or practical operational solutions."},
        {"item_id": "ci_10", "trait": "Social", "reverse": True, "statement": "I prefer working purely with systems or numbers rather than people-oriented tasks."},
        {"item_id": "ci_11", "trait": "Artistic", "reverse": True, "statement": "Open-ended aesthetic styling or creative storytelling rarely captures my sustained attention."},
        {"item_id": "ci_12", "trait": "Realistic", "reverse": True, "statement": "Hands-on mechanical, lab, or physical fieldwork appeals much less to me than abstract desk tasks."},
    ],
    "teamwork": [
        {"item_id": "tw_1", "trait": "Reliability", "reverse": False, "statement": "Teammates can consistently count on me to deliver my share on schedule."},
        {"item_id": "tw_2", "trait": "Reliability", "reverse": True, "statement": "I sometimes miss team handoffs when juggling multiple priorities."},
        {"item_id": "tw_3", "trait": "Constructive Feedback", "reverse": False, "statement": "I welcome peer critique openly and apply it to improve shared deliverables."},
        {"item_id": "tw_4", "trait": "Constructive Feedback", "reverse": True, "statement": "I feel defensive when teammates suggest changes to work I already completed."},
        {"item_id": "tw_5", "trait": "Conflict Resolution", "reverse": False, "statement": "I address team disagreements early and constructively with focus on shared goals."},
        {"item_id": "tw_6", "trait": "Conflict Resolution", "reverse": True, "statement": "I tend to withdraw or stay silent until team conflicts escalate."},
        {"item_id": "tw_7", "trait": "Shared Ownership", "reverse": False, "statement": "I step in to unblock teammates even when a task falls outside my narrow scope."},
        {"item_id": "tw_8", "trait": "Shared Ownership", "reverse": True, "statement": "Once my assigned subtask is finished, team bottlenecks are not my concern."},
        {"item_id": "tw_9", "trait": "Inclusivity", "reverse": False, "statement": "I make sure quieter contributors have space to voice their ideas."},
        {"item_id": "tw_10", "trait": "Inclusivity", "reverse": True, "statement": "Meetings move better when only the most vocal members drive the agenda."},
        {"item_id": "tw_11", "trait": "Reliability", "reverse": False, "statement": "When a dependency slips, I communicate early with a revised plan rather than surprising peers."},
        {"item_id": "tw_12", "trait": "Shared Ownership", "reverse": False, "statement": "I celebrate collective team wins openly and credit teammates specifically for their contributions."},
    ],
    "learning_style": [
        {"item_id": "lr_1", "trait": "Visual-Spatial", "reverse": False, "statement": "Diagrams, architecture charts, and visual flow maps help me grasp ideas much faster than plain prose."},
        {"item_id": "lr_2", "trait": "Visual-Spatial", "reverse": True, "statement": "Visual diagrams rarely add clarity for me beyond reading text summaries."},
        {"item_id": "lr_3", "trait": "Conceptual Depth", "reverse": False, "statement": "Before memorizing steps, I insist on understanding the underlying first principles."},
        {"item_id": "lr_4", "trait": "Conceptual Depth", "reverse": True, "statement": "I prefer just knowing which formula or shortcut works without worrying why it works."},
        {"item_id": "lr_5", "trait": "Hands-On Practice", "reverse": False, "statement": "I retain new skills best by immediately building examples and testing edge cases."},
        {"item_id": "lr_6", "trait": "Hands-On Practice", "reverse": True, "statement": "I feel fully confident in a topic purely from reading or watching lectures without practicing."},
        {"item_id": "lr_7", "trait": "Structured Review", "reverse": False, "statement": "I schedule spaced-repetition reviews and concise personal study notes over time."},
        {"item_id": "lr_8", "trait": "Structured Review", "reverse": True, "statement": "I usually rely on intensive last-minute review rather than incremental study blocks."},
        {"item_id": "lr_9", "trait": "Collaborative Synthesis", "reverse": False, "statement": "Explaining a tricky concept to peers reveals gaps in my understanding and sharpens mastery."},
        {"item_id": "lr_10", "trait": "Collaborative Synthesis", "reverse": True, "statement": "Discussing study material with others slows me down compared to working strictly alone."},
        {"item_id": "lr_11", "trait": "Conceptual Depth", "reverse": False, "statement": "I enjoy testing counter-examples to discover where a rule or theorem breaks down."},
        {"item_id": "lr_12", "trait": "Structured Review", "reverse": False, "statement": "After finishing a topic, I summarize key mental models into a concise one-page reference sheet."},
    ],
    "stress_resilience": [
        {"item_id": "sr_1", "trait": "Emotional Recovery", "reverse": False, "statement": "After a tough setback or mistake, I regain focus and composure relatively quickly."},
        {"item_id": "sr_2", "trait": "Emotional Recovery", "reverse": True, "statement": "A single unexpected error tends to derail my focus for the rest of the day."},
        {"item_id": "sr_3", "trait": "Pressure Composure", "reverse": False, "statement": "Tight exam or project deadlines help me sharpen priorities rather than panic."},
        {"item_id": "sr_4", "trait": "Pressure Composure", "reverse": True, "statement": "Seeing a countdown clock or urgent deadline significantly clouds my reasoning."},
        {"item_id": "sr_5", "trait": "Cognitive Reframing", "reverse": False, "statement": "When plans fall apart, I treat obstacles as actionable diagnostics rather than personal failure."},
        {"item_id": "sr_6", "trait": "Cognitive Reframing", "reverse": True, "statement": "Under stress, I struggle to see constructive alternatives beyond the initial failure."},
        {"item_id": "sr_7", "trait": "Boundary Setting", "reverse": False, "statement": "I protect rest and recovery periods deliberately during demanding weeks to prevent burnout."},
        {"item_id": "sr_8", "trait": "Boundary Setting", "reverse": True, "statement": "I regularly say yes to extra commitments even when my workload is already unsustainable."},
        {"item_id": "sr_9", "trait": "Sustained Optimism", "reverse": False, "statement": "Even during difficult transitions, I stay confident that steady effort will produce progress."},
        {"item_id": "sr_10", "trait": "Sustained Optimism", "reverse": True, "statement": "Prolonged uncertainty makes me expect the worst outcome by default."},
        {"item_id": "sr_11", "trait": "Pressure Composure", "reverse": False, "statement": "When multiple priorities collide unexpectedly, I sequence the top task calmly without flustering."},
        {"item_id": "sr_12", "trait": "Cognitive Reframing", "reverse": False, "statement": "I separate constructive criticism of my output from feelings about my personal worth."},
    ],
    "creativity_innovation": [
        {"item_id": "cr_1", "trait": "Idea Fluency", "reverse": False, "statement": "When faced with an open challenge, I quickly generate multiple distinct candidate solutions."},
        {"item_id": "cr_2", "trait": "Idea Fluency", "reverse": True, "statement": "I prefer selecting one standard textbook solution immediately rather than brainstorming alternatives."},
        {"item_id": "cr_3", "trait": "Curiosity & Exploration", "reverse": False, "statement": "I actively explore topics outside my primary discipline out of pure intellectual curiosity."},
        {"item_id": "cr_4", "trait": "Curiosity & Exploration", "reverse": True, "statement": "I rarely read or explore fields unrelated to my immediate tasks or goals."},
        {"item_id": "cr_5", "trait": "Experimentation", "reverse": False, "statement": "I enjoy running small prototypes and safe experiments even when half of them may fail."},
        {"item_id": "cr_6", "trait": "Experimentation", "reverse": True, "statement": "I avoid testing unconventional ideas unless success is virtually guaranteed beforehand."},
        {"item_id": "cr_7", "trait": "Cross-Domain Synthesis", "reverse": False, "statement": "I often solve technical problems by adapting analogies from unrelated domains like biology or design."},
        {"item_id": "cr_8", "trait": "Cross-Domain Synthesis", "reverse": True, "statement": "Each discipline has its own strict rules, and cross-domain metaphors usually distract from precision."},
        {"item_id": "cr_9", "trait": "Originality", "reverse": False, "statement": "Colleagues frequently describe my proposals as fresh perspectives that challenge routine assumptions."},
        {"item_id": "cr_10", "trait": "Originality", "reverse": True, "statement": "I feel most comfortable following proven templates exactly as previously implemented."},
        {"item_id": "cr_11", "trait": "Idea Fluency", "reverse": False, "statement": "During brainstorming sessions, I build playfully on half-formed ideas rather than filtering too early."},
        {"item_id": "cr_12", "trait": "Experimentation", "reverse": False, "statement": "I keep an ongoing notebook of unanswered questions and experimental side-projects."},
    ],
    "conflict_negotiation": [
        {"item_id": "cn_1", "trait": "Collaborative Solving", "reverse": False, "statement": "During disagreements, I look for win-win options that address every party's core constraint."},
        {"item_id": "cn_2", "trait": "Collaborative Solving", "reverse": True, "statement": "Most negotiations are zero-sum where one person's gain automatically requires another's loss."},
        {"item_id": "cn_3", "trait": "Principled Assertiveness", "reverse": False, "statement": "I state non-negotiable standards calmly and firmly without resorting to personal blame."},
        {"item_id": "cn_4", "trait": "Principled Assertiveness", "reverse": True, "statement": "I often concede important priorities just to end an uncomfortable conversation quickly."},
        {"item_id": "cn_5", "trait": "Perspective Taking", "reverse": False, "statement": "Before proposing terms, I articulate the other side's goals accurately so they feel understood."},
        {"item_id": "cn_6", "trait": "Perspective Taking", "reverse": True, "statement": "In tense disputes, I focus solely on proving why my own stance is logically superior."},
        {"item_id": "cn_7", "trait": "De-escalation", "reverse": False, "statement": "When voices rise or frustration spikes, I intentionally slow down and refocus on shared facts."},
        {"item_id": "cn_8", "trait": "De-escalation", "reverse": True, "statement": "Heated pushback usually causes me to match the other person's intensity immediately."},
        {"item_id": "cn_9", "trait": "Constructive Compromise", "reverse": False, "statement": "I comfortably trade lower-priority preferences in exchange for alignment on critical outcomes."},
        {"item_id": "cn_10", "trait": "Constructive Compromise", "reverse": True, "statement": "Once I set an opening position, adjusting terms feels like a sign of weakness."},
        {"item_id": "cn_11", "trait": "Perspective Taking", "reverse": False, "statement": "I actively look for hidden shared interests beneath superficially opposing proposals."},
        {"item_id": "cn_12", "trait": "De-escalation", "reverse": False, "statement": "When a conversation reaches an impasse, I propose objective criteria to restart collaboration."},
    ],
}


def list_personality_assessments() -> List[Dict[str, Any]]:
    return [
        {**meta, "item_count": len(PERSONALITY_BANKS[meta["slug"]]), "disclaimer": NON_CLINICAL_DISCLAIMER}
        for meta in PERSONALITY_ASSESSMENT_TYPES
    ]


def _get_meta(assessment_type: str) -> Dict[str, Any]:
    for meta in PERSONALITY_ASSESSMENT_TYPES:
        if meta["slug"] == assessment_type:
            return meta
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown personality assessment type")


async def start_personality_session(
    user: Dict[str, Any],
    assessment_type: str,
    scale_points: int = 5,
    share_code: Optional[str] = None,
) -> PersonalitySessionResponse:
    db = get_database()
    if scale_points not in (5, 7):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="scale_points must be 5 or 7")
    meta = _get_meta(assessment_type)
    items = PERSONALITY_BANKS[assessment_type]
    session_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    if share_code:
        share_doc = await db["shared_links"].find_one({"share_code": share_code.strip(), "is_active": True})
        if not share_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared personality invite link not found")
        await db["shared_links"].update_one({"_id": share_doc["_id"]}, {"$inc": {"attempts_count": 1}})

    await db["personality_responses"].insert_one(
        {
            "session_id": session_id,
            "item_id": "__session_meta__",
            "user_id": str(user["_id"]),
            "assessment_type": assessment_type,
            "scale_points": scale_points,
            "share_code": share_code.strip() if share_code else None,
            "status": "in_progress",
            "started_at": now,
        }
    )

    return PersonalitySessionResponse(
        session_id=session_id,
        assessment_type=assessment_type,
        title=meta["title"],
        description=meta["description"],
        disclaimer=NON_CLINICAL_DISCLAIMER,
        status="in_progress",
        scale_points=scale_points,  # type: ignore[arg-type]
        items=[
            PersonalityItemPublic(
                item_id=it["item_id"],
                statement=it["statement"],
                trait=it["trait"],
                assessment_type=assessment_type,
            )
            for it in items
        ],
        responses={},
        context_tags={},
        flagged_items=[],
        started_at=now,
    )


async def get_personality_session(session_id: str, user: Dict[str, Any]) -> PersonalitySessionResponse:
    db = get_database()
    meta_doc = await db["personality_responses"].find_one({"session_id": session_id, "item_id": "__session_meta__"})
    if not meta_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Personality session not found")
    if meta_doc["user_id"] != str(user["_id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    assessment_type = meta_doc["assessment_type"]
    scale_points = int(meta_doc.get("scale_points", 5))
    meta = _get_meta(assessment_type)
    items = PERSONALITY_BANKS[assessment_type]
    saved_docs = await db["personality_responses"].find(
        {"session_id": session_id, "item_id": {"$ne": "__session_meta__"}}
    ).to_list(length=200)
    responses_map = {d["item_id"]: int(d["likert_value"]) for d in saved_docs}
    context_tags = {d["item_id"]: d["context_tag"] for d in saved_docs if d.get("context_tag")}
    flagged_items = [d["item_id"] for d in saved_docs if d.get("flagged")]

    return PersonalitySessionResponse(
        session_id=session_id,
        assessment_type=assessment_type,
        title=meta["title"],
        description=meta["description"],
        disclaimer=NON_CLINICAL_DISCLAIMER,
        status=meta_doc.get("status", "in_progress"),
        scale_points=7 if scale_points == 7 else 5,
        items=[
            PersonalityItemPublic(
                item_id=it["item_id"],
                statement=it["statement"],
                trait=it["trait"],
                assessment_type=assessment_type,
            )
            for it in items
        ],
        responses=responses_map,
        context_tags=context_tags,
        flagged_items=flagged_items,
        started_at=meta_doc["started_at"],
    )


async def save_personality_response(session_id: str, user: Dict[str, Any], req: SavePersonalityResponseRequest) -> Dict[str, Any]:
    db = get_database()
    meta_doc = await db["personality_responses"].find_one({"session_id": session_id, "item_id": "__session_meta__"})
    if not meta_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Personality session not found")
    if meta_doc["user_id"] != str(user["_id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if meta_doc.get("status") == "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Assessment already completed")

    scale_points = int(meta_doc.get("scale_points", 5))
    if req.likert_value < 1 or req.likert_value > scale_points:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"likert_value must be between 1 and {scale_points} for this inventory session.",
        )

    bank = {it["item_id"]: it for it in PERSONALITY_BANKS[meta_doc["assessment_type"]]}
    if req.item_id not in bank:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid personality statement ID")

    update_set: Dict[str, Any] = {
        "session_id": session_id,
        "item_id": req.item_id,
        "user_id": str(user["_id"]),
        "assessment_type": meta_doc["assessment_type"],
        "likert_value": req.likert_value,
        "saved_at": datetime.now(timezone.utc),
    }
    if req.context_tag is not None:
        update_set["context_tag"] = req.context_tag
    if req.flagged is not None:
        update_set["flagged"] = req.flagged

    await db["personality_responses"].update_one(
        {"session_id": session_id, "item_id": req.item_id},
        {"$set": update_set},
        upsert=True,
    )
    return {
        "saved": True,
        "item_id": req.item_id,
        "likert_value": req.likert_value,
        "context_tag": req.context_tag,
        "flagged": req.flagged,
    }


def _trait_band(score: float) -> str:
    if score >= 70.0:
        return "High"
    if score >= 40.0:
        return "Moderate"
    return "Low"


def _trait_interpretation(trait: str, band: str) -> str:
    if band == "High":
        return f"Strong self-reported inclination toward {trait}; likely acts as a natural anchor in daily collaboration."
    if band == "Moderate":
        return f"Balanced expression of {trait}; adapts flexibly depending on situational demands and team context."
    return f"Lower self-reported emphasis on {trait}; may benefit from deliberate scaffolding or complementary partners."


async def submit_personality_assessment(session_id: str, user: Dict[str, Any]) -> PersonalityProfileResponse:
    db = get_database()
    meta_doc = await db["personality_responses"].find_one({"session_id": session_id, "item_id": "__session_meta__"})
    if not meta_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Personality session not found")
    if meta_doc["user_id"] != str(user["_id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    existing_profile = await db["personality_profiles"].find_one({"session_id": session_id})
    if existing_profile:
        return _profile_doc_to_response(existing_profile)

    assessment_type = meta_doc["assessment_type"]
    scale_points = int(meta_doc.get("scale_points", 5))
    meta = _get_meta(assessment_type)
    items = PERSONALITY_BANKS[assessment_type]

    saved_docs = await db["personality_responses"].find(
        {"session_id": session_id, "item_id": {"$ne": "__session_meta__"}}
    ).to_list(length=200)
    saved_map = {d["item_id"]: int(d["likert_value"]) for d in saved_docs}

    if len(saved_map) < len(items):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please answer all {len(items)} statements before submitting ({len(saved_map)}/{len(items)} answered).",
        )

    claimed = await db["personality_responses"].find_one_and_update(
        {"session_id": session_id, "item_id": "__session_meta__", "status": "in_progress"},
        {"$set": {"status": "submitting"}},
    )
    if not claimed:
        existing_profile = await db["personality_profiles"].find_one({"session_id": session_id})
        if existing_profile:
            return _profile_doc_to_response(existing_profile)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Personality assessment already submitting or completed")

    reverse_sum = scale_points + 1
    denom = float(scale_points - 1)
    mid_default = (scale_points + 1) / 2.0

    trait_buckets: Dict[str, List[float]] = {}
    for it in items:
        raw = saved_map[it["item_id"]]
        adjusted = (reverse_sum - raw) if it.get("reverse") else raw
        trait_buckets.setdefault(it["trait"], []).append(float(adjusted))

    trait_scores: List[TraitScoreDetail] = []
    for trait in meta["dimensions"]:
        vals = trait_buckets.get(trait, [mid_default])
        avg = sum(vals) / len(vals)
        normalized = round(max(0.0, min(100.0, ((avg - 1.0) / denom) * 100.0)), 1)
        band = _trait_band(normalized)
        trait_scores.append(
            TraitScoreDetail(
                trait=trait,
                score=normalized,
                band=band,
                interpretation=_trait_interpretation(trait, band),
            )
        )

    sorted_traits = sorted(trait_scores, key=lambda t: t.score, reverse=True)
    top_two = sorted_traits[:2]
    low_traits = [t for t in sorted_traits if t.score < 50.0]

    strength_indicators = [f"Elevated {t.trait} ({t.score}/100) supports proactive effectiveness in related situations." for t in top_two]
    development_areas = (
        [f"Building intentional habits around {t.trait} ({t.score}/100) can broaden adaptability." for t in low_traits[:2]]
        if low_traits
        else ["Maintain balanced self-reflection across all dimensions as responsibilities grow."]
    )

    work_prefs = [
        f"Environments that reward {top_two[0].trait.lower()} and allow {top_two[1].trait.lower()} contribution.",
        "Clear expectations paired with constructive feedback loops aligned to your profile.",
    ]
    comm_tendencies = [
        f"Primary profile orientation centers on {top_two[0].trait} ({top_two[0].band}) and {top_two[1].trait} ({top_two[1].band}).",
        "Adapts best when discussion agendas distinguish open brainstorming from final decision alignment.",
    ]

    overall_summary = (
        f"Your {meta['title']} self-profile highlights strongest resonance with {top_two[0].trait} ({top_two[0].score}/100) "
        f"and {top_two[1].trait} ({top_two[1].score}/100). Use these normalized indicators as a practical reflection tool."
    )

    now = datetime.now(timezone.utc)
    profile_doc = {
        "session_id": session_id,
        "user_id": str(user["_id"]),
        "assessment_type": assessment_type,
        "title": meta["title"],
        "overall_summary": overall_summary,
        "trait_scores": [t.model_dump() for t in trait_scores],
        "strength_indicators": strength_indicators,
        "development_areas": development_areas,
        "work_environment_preferences": work_prefs,
        "communication_tendencies": comm_tendencies,
        "disclaimer": NON_CLINICAL_DISCLAIMER,
        "created_at": now,
    }
    res = await db["personality_profiles"].insert_one(profile_doc)
    profile_doc["_id"] = res.inserted_id

    await db["personality_responses"].update_one(
        {"session_id": session_id, "item_id": "__session_meta__"},
        {"$set": {"status": "completed", "completed_at": now}},
    )
    await create_notification(
        user_id=str(user["_id"]),
        title="Personality Profile Generated",
        message=f"Your {meta['title']} reflection profile is ready to review or export.",
        category="personality",
        link=f"/personality/report/{session_id}",
    )
    return _profile_doc_to_response(profile_doc)


def _profile_doc_to_response(doc: Dict[str, Any]) -> PersonalityProfileResponse:
    return PersonalityProfileResponse(
        profile_id=str(doc["_id"]),
        session_id=doc["session_id"],
        assessment_type=doc["assessment_type"],
        title=doc["title"],
        overall_summary=doc["overall_summary"],
        trait_scores=[TraitScoreDetail(**t) for t in doc.get("trait_scores", [])],
        strength_indicators=doc.get("strength_indicators", []),
        development_areas=doc.get("development_areas", []),
        work_environment_preferences=doc.get("work_environment_preferences", []),
        communication_tendencies=doc.get("communication_tendencies", []),
        disclaimer=doc.get("disclaimer", NON_CLINICAL_DISCLAIMER),
        created_at=doc["created_at"],
    )


async def get_personality_profile(session_id: str, user: Dict[str, Any]) -> PersonalityProfileResponse:
    db = get_database()
    doc = await db["personality_profiles"].find_one({"session_id": session_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Personality profile not found")
    if doc["user_id"] != str(user["_id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return _profile_doc_to_response(doc)
