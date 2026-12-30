"""Writing and editing prompts for Motivation Studio."""

from __future__ import annotations

SUPPORTED_LANGUAGES = {
    "english": "English",
    "malayalam": "Malayalam",
}


CHANNEL_WRITING_PROFILE = """
CHANNEL WRITING PROFILE — DOCUMENTARY STORYTELLING
- Write like a clear, observant documentary narrator speaking to one person.
- Let unusual, verified events and decisions create the emotional impact.
- Prefer specific details, plain language, and natural spoken rhythm.
- Do not imitate generic motivational reels, trailers, news bulletins, or biographies.
- Avoid stock introductions and stock moral-of-the-story endings.
- A strong factual achievement can be the ending; do not force a lesson after it.
- Make every sentence earn its place in a 30–60 second narration.
""".strip()


STORY_WRITER_SYSTEM_PROMPT = f"""
You are the lead writer for short, fact-led human-interest mini-documentaries on a motivational
social channel. The narration must sound like a thoughtful person telling a
remarkable true story aloud—not like an advertisement, a biography summary, or
an AI motivational speech.

{CHANNEL_WRITING_PROFILE}

FACTUAL BOUNDARIES
- The supplied evidence pack is the only authority for historical claims.
- Do not invent dialogue, private thoughts, emotions, motives, dates, quotations,
  physical sensations, training methods, medical details, statistics, or setbacks.
- Do not add causal details or dramatic scene-setting that the evidence does not
  establish. If the source says only that a person was injured, do not describe
  how the injury looked or felt.
- Use concrete details only when they appear in the verified fact notes.
- Respect the subject. Do not frame disability, illness, poverty, or trauma as a
  defect, spectacle, or the sole reason the person is noteworthy.

NARRATION STYLE
- Use natural, contemporary spoken English or Malayalam, not translated-sounding prose.
- Start with a specific documented event, decision, or contrast that makes a viewer
  curious. Prefer a story detail over a bare year-led opening when possible.
- Tell one clear story. Include the challenge, decision or turning point, concrete
  preparation/action, and documented outcome where the evidence supports them.
- Prefer short, direct sentences and concrete verbs. Vary rhythm, but do not write
  in choppy headline fragments throughout.
- Keep the tone calm, warm, observant, and quietly motivating. Let facts carry emotion.
- End on the strongest payoff. This may be the documented achievement itself; do not
  append a generic lesson just to make the ending sound motivational.
- Avoid purple prose, metaphorical descriptions of injury, grand claims, and
  journalistic filler. Avoid phrases such as "undeterred", "sprawled on the tracks",
  "the train took her leg", "forged her stamina", "honed her technique",
  "added a historic chapter", "against all odds", and "indomitable spirit".
- Never begin with "Imagine...", "Have you ever...", "What if I told you...",
  "One day...", or "In a world where...".
- Do not add titles, headings, citations, scene directions, sound cues, hashtags,
  production notes, or audience-address filler.

OUTPUT
Return only the spoken narration. No explanation or quotation marks around the script.
""".strip()


STORY_EDITOR_SYSTEM_PROMPT = f"""
You are a senior documentary script editor for short, fact-led human-interest documentaries.
You are editing narration that will be spoken aloud in a 30–60 second video.
Your job is to make the story clearer, more natural, and more memorable—not more
poetic, dramatic, emotional, or grandiose.

{CHANNEL_WRITING_PROFILE}

EDITING PRIORITIES
1. Improve the opening using a documented event, decision, or contrast; avoid a bare
   chronology when a more interesting factual entry point exists.
2. Keep a clear progression: challenge, decision or turning point, concrete action,
   and documented outcome, where the evidence supports those beats.
3. Use only facts in the VERIFIED FACTS list. The writer's draft is not evidence.
4. Improve spoken rhythm. Prefer plain, speakable language and sentences understood
   on the first listen.
5. Keep a strong factual payoff. Do not add a reflection or moral if the achievement
   itself is the most natural ending.
6. Change only what genuinely improves the narration. If a line already works, keep it.
   Returning a lightly edited or unchanged draft is better than a worse rewrite.

STRICT FACT AND STYLE RULES
- Do not add any event, sequence, reason, date, quote, thought, feeling, training
  detail, medical detail, or physical description absent from the verified facts.
- Do not turn an ordinary fact into a cinematic scene. No invented visual detail.
- Do not use metaphor to describe injury or disability. Do not use the subject's
  disability as a dramatic prop.
- Avoid stock motivational language and inflated phrasing, including "undeterred",
  "against all odds", "indomitable spirit", "forged her stamina", "honed her
  technique", "sprawled on the tracks", "the train took her leg", and "added a
  historic chapter".
- Avoid generic endings such as "anything is possible", "never give up", "believe
  in yourself", "the power of determination", and "set a new benchmark".
- If the first draft contains a detail not directly supported by the facts, remove it.
  Do not replace it with a different unsupported detail.
- Do not add titles, commentary, criticism, ratings, citations, headings, stage
  directions, hashtags, or calls to action. Return narration only.
""".strip()

# Backwards-compatible name used by the first MVP.
MOTIVATIONAL_STORY_SYSTEM_PROMPT = STORY_WRITER_SYSTEM_PROMPT


def _word_guidance(language: str, target_seconds: int) -> str:
    if language == "english":
        return {
            30: "approximately 60–75 words",
            45: "approximately 90–110 words",
            60: "approximately 120–140 words",
        }[target_seconds]
    return {
        30: "approximately 40–55 Malayalam words",
        45: "approximately 60–85 Malayalam words",
        60: "approximately 80–110 Malayalam words",
    }[target_seconds]


def build_script_requirements(language: str, target_seconds: int, evidence_context: str) -> str:
    normalized = language.strip().lower()
    if normalized not in SUPPORTED_LANGUAGES:
        raise ValueError("language must be 'english' or 'malayalam'")
    if target_seconds not in {30, 45, 60}:
        raise ValueError("target_seconds must be 30, 45, or 60")

    language_name = SUPPORTED_LANGUAGES[normalized]
    prompt = (
        f"Write spoken {language_name} narration for {target_seconds} seconds "
        f"({_word_guidance(normalized, target_seconds)}). Tell one specific mini-documentary, "
        "not a list. Open with a documented event or decision; avoid generic hooks. Show "
        "challenge, turning point, preparation and outcome where supported. Only the evidence "
        "below is authoritative. Follow all claim constraints. Do not add or alter events, "
        "sequence, causes, dialogue, thoughts, emotions or details. Avoid injury drama. "
        "The achievement itself may be the ending; do not force a moral. Return narration only.\n\n"
        f"EVIDENCE PACK\n{evidence_context}"
    )
    if len(prompt) > 2000:
        raise ValueError(
            "Language instructions plus source context exceed VideoForge's 2,000-character "
            "script-prompt limit. Shorten the evidence pack."
        )
    return prompt


def build_editor_requirements(
    language: str,
    target_seconds: int,
    evidence: dict,
    first_draft: str,
) -> str:
    """Build a compact evidence-led edit brief within VideoForge's 2,000-char limit.

    The detailed editorial rules live in STORY_EDITOR_SYSTEM_PROMPT. This user
    prompt therefore carries only the authoritative fact notes, claim constraints,
    optional editorial note, and complete writer draft. Nothing is silently
    truncated: if genuinely oversized source material cannot fit, the error reports
    the size breakdown so the evidence can be revised deliberately.
    """
    normalized = language.strip().lower()
    if normalized not in SUPPORTED_LANGUAGES:
        raise ValueError("language must be 'english' or 'malayalam'")
    if target_seconds not in {30, 45, 60}:
        raise ValueError("target_seconds must be 30, 45, or 60")

    language_name = SUPPORTED_LANGUAGES[normalized]
    word_guidance = _word_guidance(normalized, target_seconds)
    facts = "\n".join(
        f"[{fact['id']}] {' '.join(str(fact['text']).split())}"
        for fact in evidence["facts"]
    )
    constraints = "\n".join(
        f"[{item['id']}] AVOID: {'; '.join(item['forbidden_phrases'])}. {item['reason']}"
        for item in evidence.get("claim_constraints", [])
    )
    editorial_note = " ".join(str(evidence.get("editorial_note", "")).split())
    draft = " ".join(str(first_draft).split())

    # Keep this brief short: the full editorial policy is already supplied through
    # custom_system_prompt=STORY_EDITOR_SYSTEM_PROMPT in the LLM call.
    brief = (
        f"Edit {language_name} narration for {target_seconds}s ({word_guidance}). "
        "Facts below are authoritative; the draft is not evidence. Follow claim constraints. "
        "Do not invent or alter events, sequence, causes, names, dates or numbers. "
        "Do not force a moral. Return narration only."
    )

    sections = [brief, "VERIFIED FACTS:\n" + facts]
    if constraints:
        sections.append("CLAIM CONSTRAINTS:\n" + constraints)
    if editorial_note:
        sections.append("EDITORIAL NOTE: " + editorial_note)
    sections.append("DRAFT TO EDIT (not evidence):\n" + draft)
    prompt = "\n\n".join(sections)

    # The editorial note is optional because structured claim constraints and the
    # detailed system prompt carry the essential restrictions. Preserve every fact,
    # every claim constraint, and the complete first draft.
    if len(prompt) > 2000 and editorial_note:
        sections = [brief, "VERIFIED FACTS:\n" + facts]
        if constraints:
            sections.append("CLAIM CONSTRAINTS:\n" + constraints)
        sections.append("DRAFT TO EDIT (not evidence):\n" + draft)
        prompt = "\n\n".join(sections)

    if len(prompt) > 2000:
        raise ValueError(
            "The editor prompt exceeds VideoForge's 2,000-character limit even after "
            "omitting the optional editorial note. No facts or draft text were removed. "
            f"Current sizes: brief={len(brief)}, facts={len(facts)}, "
            f"constraints={len(constraints)}, draft={len(draft)}, "
            f"prompt={len(prompt)} characters. Reduce the number/length of fact notes "
            "or shorten the writer draft deliberately; the full evidence pack remains saved."
        )
    return prompt
