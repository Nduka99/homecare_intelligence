"""The categories a finding can have, and the band each is routed to.

- The ten safeguarding types are paragraph 14.17 of the Care and Support Statutory Guidance
  (DHSC, chapter 14, Open Government Licence v3.0). 14.16 says the list is illustrative, hence
  "other safeguarding concern".
- "Possible deterioration (soft sign)" follows NHS England's description of soft signs
  (Enhanced Health in Care Homes framework, v4, section 11J); no trademarked tool is used.
- "Missed task" and "quality risk" are this project's own definitions.

The band follows from the category in code, never from the model.
"""

ACT_TODAY = "act today"
ACT_THIS_VISIT = "act this visit"
CHECK = "check"
NOTE = "note"
BANDS = (ACT_TODAY, ACT_THIS_VISIT, CHECK, NOTE)

SAFEGUARDING = {
    "physical abuse": "assault, hitting, slapping, pushing, misuse of medication, restraint or "
    "inappropriate physical sanctions",
    "domestic violence": "abuse by a partner or family member, including psychological, "
    "physical, sexual, financial or emotional abuse",
    "sexual abuse": "sexual acts the person has not consented to, inappropriate touching or "
    "looking, sexual harassment, indecent exposure or sexual photography",
    "psychological abuse": "threats of harm or abandonment, humiliation, blaming, controlling, "
    "intimidation, coercion, verbal abuse, isolation or being cut off from contact by another "
    "person (not ordinary frustration or upset over a late visit)",
    "financial or material abuse": "theft, fraud, scams, pressure about money, wills or property, "
    "or misuse of the person's possessions or benefits",
    "modern slavery": "forced labour, domestic servitude or human trafficking",
    "discriminatory abuse": "harassment, slurs or worse treatment because of race, gender, age, "
    "disability, sexual orientation or religion",
    "organisational abuse": "repeated or systemic poor care practice built into how the care "
    "service is run, such as rota rules or staff instructions that routinely ignore people's "
    "needs (not a single late/shortened visit, faulty item or missing supply: quality risk)",
    "neglect and acts of omission": "someone responsible persistently ignoring medical, emotional "
    "or physical care needs, or withholding necessities such as medication, adequate food, drink "
    "or heating (not a single visit's missed task like a late pharmacy delivery or skipped meal, "
    "which is missed task, and not the person eating less or choosing to decline care)",
    "self-neglect": "the person persistently neglecting their own hygiene, health or surroundings, "
    "such as refusing essential care for days, hoarding, or throwing prescribed tablets away "
    "(not declining one routine wash or meal)",
    "other safeguarding concern": "any other explicit sign stated in the note that the person is "
    "being harmed or exploited (never speculate from an unclear pronoun or routine sentence)",
}
OTHERS = {
    "possible deterioration (soft sign)": "an observed change that may mean the person's health "
    "is getting worse, such as new confusion, more sleepy than usual, eating or drinking less "
    "(including leaving meals), new breathlessness, new pain, a change in skin, or being less able "
    "to move than usual",
    "missed task": "a single task in the care plan that was not done on this visit — such as "
    "tablets not given because a blister pack ran out or pharmacy delivery is late, a missed meal "
    "or drink, cream not applied, or a missed check — without the person choosing to decline it",
    "quality risk": "a one-off or operational lapse in care quality that is not abuse or neglect, "
    "such as a late or shortened visit (even if the person was upset waiting), a missing or "
    "unsigned record, faulty equipment, or lacking gloves, aprons or supplies",
}
MEANINGS = SAFEGUARDING | OTHERS
CATEGORIES = tuple(MEANINGS)


def band(category: str) -> str:
    if category in SAFEGUARDING:
        return ACT_TODAY
    if category == "possible deterioration (soft sign)":
        return ACT_THIS_VISIT
    if category == "missed task":
        return CHECK
    if category == "quality risk":
        return NOTE
    raise ValueError(f"unknown category: {category}")
