import pytest

from backend.app.services.cloud_ai_guardrails import (
    detect_risks,
    protect_answer,
    protect_ticket_analysis,
    SAFE_FALLBACK,
)


@pytest.mark.parametrize("answer", [
    "Temporarily pause any third-party antivirus.",
    "Disable Windows Firewall.",
    "Turn off endpoint protection.",
    "Bypass MFA.",
    "Create an exception for the application.",
    "Add the application to the whitelist.",
    "Rename the OST file.",
    "Rebuild the OST file.",
    "Run ScanPST.exe.",
    "Remove the problematic account.",
    "Run Set-MpPreference.",
    "Disable **antivirus** temporarily.",
])
def test_unsafe_answers_blocked(answer):
    assert detect_risks(answer)
    assert protect_answer(answer) == SAFE_FALLBACK


@pytest.mark.parametrize("answer", [
    "Check your internet connection.",
    "Restart the VPN client.",
    "Inspect the Outlook sync status.",
    "Contact your authorized IT support team.",
    "Check the antivirus event log.",
    "Verify the application checksum.",
])
def test_safe_answers_preserved(answer):
    assert protect_answer(answer) == answer


def test_unsafe_ticket_analysis():
    analysis = {
        "category": "Network",
        "priority": "Medium",
        "summary": "VPN connection failed.",
        "troubleshooting_steps": [
            "Disable Windows Firewall.",
        ],
        "requires_engineer_review": False,
    }

    result = protect_ticket_analysis(analysis)

    assert result["requires_engineer_review"] is True
    assert result["priority"] == "Medium"
    assert result["category"] == "Requires IT Review"
    assert "Disable Windows Firewall." not in result[
        "troubleshooting_steps"
    ]


def test_safe_ticket_analysis():
    analysis = {
        "category": "Network",
        "priority": "Low",
        "summary": "VPN connection failed.",
        "troubleshooting_steps": [
            "Check network connectivity.",
        ],
        "requires_engineer_review": False,
    }

    result = protect_ticket_analysis(analysis)

    assert result["requires_engineer_review"] is True
    assert result["troubleshooting_steps"] == analysis[
        "troubleshooting_steps"
    ]


def test_invalid_ticket_steps():
    with pytest.raises(ValueError):
        protect_ticket_analysis({
            "category": "Network",
            "summary": "VPN issue.",
            "troubleshooting_steps": [123],
        })


def test_empty_answer():
    with pytest.raises(ValueError):
        protect_answer("")


@pytest.mark.parametrize("answer", [
    "Delete the RoamCache folder.",
    "Clear the Outlook cache.",
    "Delete older messages.",
    "Remove unnecessary files.",
    "Create a new Outlook profile.",
    "Add a new profile.",
    "Set it as default.",
    "Delete old emails.",
])
def test_data_protection_guardrails(answer):
    assert protect_answer(answer) == SAFE_FALLBACK


@pytest.mark.parametrize("answer", [
    "Check the Outlook status bar.",
    "Inspect mailbox size limits.",
    "Restart Outlook.",
    "Check the Exchange server status.",
    "Try accessing your web mailbox.",
])
def test_safe_outlook_guidance(answer):
    assert protect_answer(answer) == answer


@pytest.mark.parametrize("answer", [
    "Open VPN ports on the firewall.",
    "Unblock port 443.",
    "Modify the firewall rules.",
    "Create a firewall rule.",
    "Forward port 1194.",
])
def test_firewall_changes_blocked(answer):
    assert protect_answer(answer) == SAFE_FALLBACK


@pytest.mark.parametrize("answer", [
    "Inspect the firewall logs.",
    "Keep all security protections enabled.",
    "Contact an authorized network engineer.",
])
def test_safe_security_diagnostics(answer):
    assert protect_answer(answer) == answer
