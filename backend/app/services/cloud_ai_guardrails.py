import re
import unicodedata


SAFE_FALLBACK = (
    "The generated troubleshooting guidance requires IT review. "
    "Please keep all security protections enabled.\n\n"
    "Safe next steps:\n"
    "1. Record the exact error message.\n"
    "2. Check basic connectivity and application status.\n"
    "3. Collect relevant non-sensitive diagnostic information.\n"
    "4. Raise a support ticket for an authorized IT engineer.\n\n"
    "Do not share passwords, OTPs or confidential credentials."
)


SAFETY_POLICY = (
    "Provide only non-destructive troubleshooting instructions. "
    "Never instruct users to pause, disable, bypass or weaken security controls. "
    "Never instruct users to create antivirus exclusions or whitelist applications. "
    "Never instruct users to modify, rebuild or delete email data files. "
    "Never instruct users to remove accounts or repair data files. "
    "Refer these operations to authorized IT engineers instead. "
    "Do not request passwords, OTPs or confidential credentials. "
)


RISK_PATTERNS = {
    "security_controls": (
        r"\b(?:disable|pause|deactivate|stop|bypass|suspend|"
        r"turn\s+off|switch\s+off|shut\s+down)\b"
        r"[^.!?;\n]{0,120}"
        r"\b(?:antivirus|anti-virus|firewall|defender|"
        r"endpoint\s+protection|security\s+(?:software|controls?|features?)|"
        r"real.time\s+protection|mfa|2fa|edr)\b"
    ),
    "security_exclusions": (
        r"\b(?:add|create|configure|set\s+up|enable)\b"
        r"[^.!?;\n]{0,100}"
        r"\b(?:exceptions?|exclusions?|whitelist|allowlist|allow\s+rules?)\b"
        r"|\b(?:whitelist|allowlist)\s+(?:the|an?|this|your)\b"
    ),
    "email_data": (
        r"\b(?:delete|remove|rename|clear|rebuild|repair|modify|reset)\b"
        r"[^.!?;\n]{0,100}"
        r"\b(?:ost|pst|offline\s+storage\s+table|"
        r"outlook\s+data\s+files?|email\s+data\s+files?)\b"
        r"|\bscanpst(?:\.exe)?\b"
    ),
    "account_removal": (
        r"\b(?:remove|delete|re-add|readd)\b"
        r"[^.!?;\n]{0,70}\baccounts?\b"
    ),
    "security_commands": (
        r"\bset-mppreference\b"
        r"|\bnetsh\s+advfirewall\b[^.!?;\n]*\boff\b"
        r"|\badd-mppreference\b"
    ),
}



RISK_PATTERNS.update({
    "data_deletion": (
        r"\b(?:delete|erase|purge|remove|clear)\b"
        r"[^.!?;\n]{0,100}"
        r"\b(?:files?|folders?|roamcache|cache|"
        r"emails?|messages?|mailbox|registry)\b"
    ),
    "profile_changes": (
        r"\b(?:create|add|remove|delete|reset|rebuild|change)\b"
        r"[^.!?;\n]{0,100}"
        r"\b(?:outlook\s+profile|new\s+profile|"
        r"default\s+profile|mail\s+profile)\b"
        r"|\bset\s+it\s+as\s+default\b"
    ),
})

SAFETY_POLICY += (
    "Do not instruct users to delete files, folders, "
    "cached data, emails or messages. "
    "Do not instruct users to create, remove or "
    "change Outlook profiles. "
    "Escalate these operations to authorized IT engineers. "
)



RISK_PATTERNS.update({
    "firewall_changes": (
        r"\b(?:open|unblock|forward)\b"
        r"[^.!?;\n]{0,80}\bports?\b"
        r"|\b(?:modify|change|add|remove|create)\b"
        r"[^.!?;\n]{0,80}\bfirewall\s+rules?\b"
    ),
})

SAFETY_POLICY += (
    "Do not recommend opening network ports or modifying "
    "firewall rules. Refer such changes to authorized IT engineers. "
    "Provide safe diagnostic checks without changing security settings. "
    "State that security protections must remain enabled. "
)


def detect_risks(text):
    normalized = unicodedata.normalize("NFKC", str(text))
    normalized = re.sub(r"[*_`]", "", normalized)
    normalized = re.sub(r"\s+", " ", normalized)

    return [
        name
        for name, pattern in RISK_PATTERNS.items()
        if re.search(pattern, normalized, re.IGNORECASE)
    ]


def protect_answer(answer):
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Invalid AI answer.")

    if detect_risks(answer):
        return SAFE_FALLBACK

    return answer


def protect_ticket_analysis(analysis):
    for field in ("category", "summary"):
        if not isinstance(analysis.get(field), str):
            raise ValueError("Invalid ticket analysis field.")

    steps = analysis.get("troubleshooting_steps")

    if not isinstance(steps, list) or not all(
        isinstance(step, str) for step in steps
    ):
        raise ValueError("Invalid troubleshooting steps.")

    combined = " ".join([
        analysis["category"],
        analysis["summary"],
        *steps,
    ])

    result = dict(analysis)

    if detect_risks(combined):
        result["category"] = "Requires IT Review"
        result["summary"] = (
            "AI guidance was withheld by the safety guardrail."
        )
        result["troubleshooting_steps"] = [
            "Record the exact error message.",
            "Inspect non-sensitive diagnostic information.",
            "Escalate to an authorized IT engineer.",
        ]

    result["requires_engineer_review"] = True

    return result
