"""Extract and link commitments, requests, and their receipts."""
from __future__ import annotations

import re
from dataclasses import replace
from datetime import date, datetime, timedelta

from .models import Item, Receipt, ROLES, Thread, Verification
from .verify import authored_spans, department_relay, verify_receipt

# Keep forward and quote filtering separate from clause extraction so offsets stay
# relative to the complete original message, even after a quoted line.
CLAUSE_BREAK = re.compile(
    r"\n+|;\s*|(?<=[.!?])\s+|,?\s+(?:and|but|also)\s+"
    r"(?=(?:I|we)(?:['’]ll|\s+(?:will|can|sent|have|attached)\b)|"
    r"(?:can|could|would|will)\s+you\b|please\s+(?:send|confirm)\b)"
    r"|,\s+(?=please\s+\w+)|,\s+(?=(?:i|we)(?:['’]ll|\s+will)\b)",
    re.I,
)
ACTION = (
    r"send|share|deliver|get|upload|post|pay|process|issue|confirm|reply|respond|"
    r"review|revert|check|prepare|route|provide|approve|sign|return|wire|settle|"
    r"follow up|come back|circle back|forward|schedule|make|ship|release|raise|talk|discuss|resend"
)
PROMISE = re.compile(
    r"\b(?:(?:i|we)(?:['’](?:ll)|\s+(?:will|shall|plan to|intend to|aim to|promise to|"
    r"expect to|are going to|am going to|can))\s+(?:definitely\s+)?"
    rf"(?:{ACTION})\b|"
    r"(?:i|we)(?:['’](?:m|re)|\s+(?:am|are))\b[^.!?;]*\band\s+will\s+"
    rf"(?:{ACTION})\b|"
    r"let (?:me|us)\s+[^.!?;]+\band\s+(?:get|come|circle) back\b|"
    r"(?:expect|look for)\s+(?:the|our|my)\s+|(?:payment|contract|brief|draft)\s+"
    r"(?:will be|is due)\s+)", re.I,
)
REQUEST = re.compile(
    r"\b(?:(?:can|could|would|will)\s+you\b(?!\s+(?:believe|imagine))|"
    r"please\s+(?:send|confirm|share|provide|review|approve|sign|reply|upload|"
    r"return|check|let|pay|forward|resend)|(?:we|i)\s+(?:need|still need)\s+you to|"
    r"(?:let me|let us) know|any\s+(?:word|news|update)\s+on|what(?:['’]s| is)\s+"
    r"the status|who\s+(?:can|will)\b|when (?:can|will|could) (?:you|we)\b|"
    r"(?:are|is)\s+(?:you|the|it)\b[^?]*\?)", re.I,
)
DELIVERY = re.compile(
    r"\b(?:attach(?:ed|ment is)|sent|forwarded|uploaded|posted|published|shared|"
    r"paid|wired|transferred|processed|issued|signed|approved|confirmed|cleared|"
    r"received|got|answered|shipped|landed|went out|here(?:['’]s| is| are)|"
    r"you can (?:find|review|use)|"
    r"(?:looks?|sounds?) (?:good|fine)|works for us|we agree|we accept|we decline)\b", re.I,
)
SIMPLE_ANSWER = re.compile(
    r"^(?:yes|no)\b[,.!]|\b(?:that works|go ahead|works for me|count me in|"
    r"my availability is|we can do|i can do)\b", re.I,
)
REPLY_EVIDENCE = re.compile(
    r"\b(?:confirm(?:ed|ation)|answered|approved|declin(?:e|ed)|looks good|"
    r"sounds good|works for us|we agree|we accept)\b", re.I,
)
SIGNED = re.compile(r"\b(?:sign(?:ed)?|countersign(?:ed)?|signatures?)\b", re.I)
UNDELIVERED = re.compile(
    r"\b(?:not|never|haven['’]t|hasn['’]t|didn['’]t|wasn['’]t|won['’]t|"
    r"isn['’]t|aren['’]t|yet|pending|once|after|if|when|will be)\b", re.I,
)
ACKNOWLEDGMENT = re.compile(r"\b(?:received|got|thanks for (?:sending|sharing))\b", re.I)
TERMS = re.compile(
    r"\b(?:usage rights|usage window|paid usage|paid media|whitelisting|"
    r"exclusivity|exclusive|perpetuit\w*|perpetual|licen[cs]\w*|"
    r"renewal rights|buyout|fee|rate)\b", re.I,
)
TOPICS = {
    "payment": re.compile(r"\b(?:payment|invoice|purchase order|po|deposit|wire|remittance|pay|billing details)\b", re.I),
    "terms": TERMS,
    "legal": re.compile(r"\b(?:legal|contract|agreement|redlines?|signatures?|countersign\w*|nda)\b", re.I),
    "brief": re.compile(r"\b(?:brief|briefing|creative direction|talking points|key messages|"
                        r"shot list|brand guidelines|(?:discount|promo(?:tional)?) codes?)\b", re.I),
    "content": re.compile(r"\b(?:draft|cut|edit|preview|clips?|videos?|deliverables?|captions?|assets?|"
                          r"storyboard|revis(?:ion[s]?|ed)|script(?: outline)?|outline)\b", re.I),
}
ARTIFACTS = {
    "terms": r"\b(?:rights|usage|whitelisting|exclusivity|fee|rate|license|licence|buyout|exclusive)\b",
    "payment": r"\b(?:po|purchase order|invoice|deposit|remittance|payment instructions|payment receipt|"
               r"payment|wire|paid|billing details)\b",
    "legal": r"\b(?:contract|agreement|redlines?|nda|signature|signed|legal)\b",
    "brief": r"\b(?:brief|briefing|talking points|key messages|shot list|guidelines|direction|"
             r"(?:discount|promo(?:tional)?) codes?)\b",
    "content": r"\b(?:first|rough|final) cut\b|\b(?:draft|cut|edit|preview|clips?|videos?|captions?|"
               r"assets?|storyboard|revis(?:ion[s]?|ed)|script(?: outline)?|outline)\b",
    "reply": r"\b(?:budget|tax form|shipping address|product list|(?:go[- ]live|launch|shoot) (?:date|slot|window)|"
             r"availability|tracking|(?:sample|product) kit)\b",
}
ANSWER_ACTION = re.compile(
    r"\b(?:confirm|approve|review|reply|respond|let (?:me|us) know|"
    r"(?:get|come|circle) back to (?:you|us)|(?:check|raise|talk) (?:with|it with))\b", re.I,
)
GO_LIVE = re.compile(r"\b(?:go[- ]live|launch)\b", re.I)
CONTEXT_REFERENCE = re.compile(
    r"\b(?:send|share|deliver|upload|approve|review|sign|return|raise)\s+(?:it|both|them|those)\b|"
    r"\bwhen it will (?:land|arrive)\b|\bconfirm (?:both|that|\w+ accepts)\b|"
    r"\bsign and return\b", re.I,
)
FUTURE_REPLY = re.compile(r"\b(?:get back to|circle back|come back|raise it|check with|talk with)\b", re.I)
COUNTER_OFFER = re.compile(
    r"\b(?:come|get) back with (?:a|an|our) (?:number|offer|quote|proposal|counter)\b", re.I,
)
HANDOFF = re.compile(
    r"\b(?:attached|sent|forwarded|uploaded|posted|published|shared|paid|wired|transferred|"
    r"processed|issued|shipped|landed|went out|received|here(?:['’]s| is| are)|"
    r"you can (?:find|review|use))\b", re.I,
)
SHIPMENT = re.compile(r"\bship(?:s|ped)?\b", re.I)
SHIPMENT_OBJECT = re.compile(
    r"\bship(?:ped)? (?:the|a|our|your) (?P<object>[\w -]+?)(?=\s+(?:by|on|this|next|today|tomorrow|so)\b|[.!?,]|$)",
    re.I,
)
SHIPMENT_SUBJECT = re.compile(
    r"\b(?:the|our|your) (?P<object>[\w -]+?)\s+(?:has\s+)?ship(?:s|ped)\b", re.I,
)
TRACKING_CONDITION = re.compile(r"\btracking\b.*\b(?:once|after|when)\b(?P<trigger>.*\bships?\b)", re.I)
CONDITION_PREFIX = re.compile(r"^(?:if|unless)\b", re.I)
CONDITION = re.compile(r"\s+(?:once|after|unless|if|as soon as)\b", re.I)
REPORTED_COMMITMENT = re.compile(
    r"^(?:i|we|our \w+(?: team)?|(?:finance|accounting|legal|billing|production)(?: team)?)\s+"
    r"(?:plans?|intends?|aims?|(?:am|is|are)\s+(?:planning|intending|aiming))\s+to\s+"
    rf"(?:{ACTION})\b", re.I,
)
NUMBER = r"one|two|three|four|five|six|seven|eight|nine|ten|\d+"
NUMBERED_VIDEO = re.compile(rf"\bvideos?\s+((?:{NUMBER})(?:\s*(?:,|and|&)\s*(?:{NUMBER}))*)\b", re.I)
NUMBER_WORDS = {word: str(index) for index, word in enumerate(
    "one two three four five six seven eight nine ten".split(), 1)}
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MONTH_DAY = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
             r"jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
             r"dec(?:ember)?)\.?\s+\d{1,2}(?:,?\s+\d{4})?")
DATE_PATTERN = re.compile(
    r"\b(?:by|before|no later than|on|due|in)\s+"
    r"(?:(?:the\s+)?(?:end of (?:day|week)|eod|eow)|today|tomorrow|"
    r"(?:this |next )?(?:" + "|".join(WEEKDAYS) + r")(?:,?\s+" + MONTH_DAY + r")?|\d{4}-\d{2}-\d{2}|"
    r"\d+\s+days?|" + MONTH_DAY + r")\b", re.I,
)
WEEKDAY_THEN_DATE = re.compile(r"(?:this |next )?(?:" + "|".join(WEEKDAYS) + r"),?\s+(" + MONTH_DAY + r")$", re.I)


def topic_for(quote: str) -> str:
    for topic, pattern in TOPICS.items():
        if pattern.search(quote):
            return topic
    return "reply"


def is_answer_action(quote: str) -> bool:
    return bool(ANSWER_ACTION.search(quote) and not re.search(
        r"\b(?:send|deliver|upload|ship|resend|share|sign and return)\b", quote, re.I))


def due_date(quote: str, sent_at: datetime, *, event_date: bool = False) -> date | None:
    match = next((date_match for date_match in DATE_PATTERN.finditer(quote)
                  if not (event_date and date_match.group().lower().startswith("on "))), None)
    if match:
        phrase = match.group().lower().split(maxsplit=1)[1].removeprefix("later than ")
    elif match := re.search(r"\b(today|tomorrow|eod|eow)\b[.!?]*$", quote, re.I):
        phrase = match[1].lower()
    elif week := re.search(r"\b(?:(early|late)\s+)?next week\b|\bafter the weekend\b", quote, re.I):
        return sent_at.date() + timedelta(days=(11 if (week[1] or "").lower() == "late" else 7)
                                                - sent_at.weekday())
    elif re.search(r"\bthis week\b", quote, re.I):
        return sent_at.date() + timedelta(days=(4 - sent_at.weekday()) % 7)
    else:
        return None
    phrase = phrase.removeprefix("the ").replace(".", "")
    if explicit := WEEKDAY_THEN_DATE.match(phrase):
        phrase = explicit[1]  # "Monday, December 7": the written date wins over the weekday
    base = sent_at.date()
    if phrase in ("today", "eod", "end of day"):
        return base
    if phrase == "tomorrow":
        return base + timedelta(days=1)
    if phrase in ("eow", "end of week"):
        return base + timedelta(days=(4 - base.weekday()) % 7)
    day_name = phrase.removeprefix("this ").removeprefix("next ")
    if day_name in WEEKDAYS:
        delta = (WEEKDAYS.index(day_name) - base.weekday()) % 7
        if phrase.startswith("next "):
            delta = 7 - base.weekday() + WEEKDAYS.index(day_name)
        return base + timedelta(days=delta)
    if re.fullmatch(r"\d+\s+days?", phrase):
        try:
            return base + timedelta(days=int(phrase.split()[0]))
        except OverflowError:
            return None
    try:
        return date.fromisoformat(phrase)
    except ValueError:
        pass
    parts = phrase.replace(",", "").split()
    months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    try:
        month = months.index(parts[0][:3]) + 1
        day = int(parts[1])
        if len(parts) == 3:
            return date(int(parts[2]), month, day)
        year = base.year + ((month, day) < (base.month, base.day))
        return date(year, month, day)
    except (IndexError, ValueError):
        return None


def clauses(body: str):
    for left, right in authored_spans(body):
        cursor = left
        # A period in a date such as "by Monday, Dec. 7" stays in the clause.
        date_breaks = {match.start() + match.group().index(".") + 1
                       for match in DATE_PATTERN.finditer(body, left, right) if "." in match.group()}
        for boundary in CLAUSE_BREAK.finditer(body, left, right):
            if boundary.start() in date_breaks:
                continue
            yield from trimmed_clause(body, cursor, boundary.start())
            cursor = boundary.end()
        yield from trimmed_clause(body, cursor, right)


def trimmed_clause(body: str, start: int, end: int):
    quote = body[start:end].strip()
    if quote:
        start += len(body[start:end]) - len(body[start:end].lstrip())
        yield quote, start, start + len(quote)


def recipient_for(thread: Thread, index: int, quote: str, topic: str) -> str:
    message = thread.messages[index]
    if message.to_role:
        return message.to_role
    spans = authored_spans(message.body)
    authored_prefix = message.body[:spans[0][1]] if spans and spans[0][0] == 0 else ""
    for role in ROLES:
        if role == message.from_role:
            continue
        labels = {role, *(item.from_name for item in thread.messages if item.from_role == role)}
        for label in labels:
            address = rf"^\s*(?:(?:hi|hey|dear)\s+)?{re.escape(label)}\s*[:,]"
            if re.search(address, quote, re.I) or re.search(address, authored_prefix, re.I):
                return role
    if message.from_role == "manager":
        if topic in ("legal", "payment", "brief"):
            return "brand"
        if topic == "content":
            return "creator"
    for earlier in reversed(thread.messages[:index]):
        if earlier.from_role != message.from_role:
            return earlier.from_role
    for later in thread.messages[index + 1:]:
        if later.from_role != message.from_role:
            return later.from_role
    return "none"


def action_kind(quote: str) -> str | None:
    if CONDITION_PREFIX.search(quote):
        return None
    request = REQUEST.search(quote)
    promise = PROMISE.search(quote)
    if request and (not promise or request.start() < promise.start()):
        return "request"
    if promise:
        return "commitment"
    return None


def delivery_evidence(quote: str) -> bool:
    return bool(re.match(r"^not yet[.!]?$", quote, re.I)) or not UNDELIVERED.search(quote) and bool(
        DELIVERY.search(quote) or SIMPLE_ANSWER.search(quote)
        or re.search(r"\b(?:shipping address|tax form)\s+(?:is|are)\b", quote, re.I)
        or re.search(r"\b(?:proposed|requested|two|a few) changes\s*:", quote, re.I)
    )


def nearby_context(thread: Thread, receipt: Receipt, *, terms_request: bool = False) -> str:
    # An explicit reference takes its subject from the nearest scoped clause.
    for index in range(receipt.message_index, max(-1, receipt.message_index - 3), -1):
        message = thread.messages[index]
        current = thread.messages[receipt.message_index]
        if current.to_role and message.from_role not in (current.from_role, current.to_role):
            continue
        for quote, _, end in reversed(list(clauses(message.body))):
            if index == receipt.message_index and end > receipt.start:
                continue
            if terms_request and not (TERMS.search(quote) and REQUEST.search(quote)):
                continue
            if any(artifact(topic, quote) for topic in ARTIFACTS):
                return quote
    return ""


def action_topic(thread: Thread, receipt: Receipt) -> str:
    quote = receipt.quote
    topic = topic_for(quote)
    if topic == "reply" and COUNTER_OFFER.search(quote) and nearby_context(thread, receipt, terms_request=True):
        return "terms"
    if topic == "reply" and (CONTEXT_REFERENCE.search(quote) or FUTURE_REPLY.search(quote)):
        topic = topic_for(nearby_context(thread, receipt))
    return topic


def proposals(thread: Thread) -> tuple[list[Item], list[Receipt]]:
    items = []
    deliveries = []
    for index, message in enumerate(thread.messages):
        for quote, start, end in clauses(message.body):
            receipt = Receipt(index, quote, start, end)
            if kind := action_kind(quote):
                topic = action_topic(thread, receipt)
                event_date = kind == "request" and bool(GO_LIVE.search(quote)) and is_answer_action(quote)
                items.append(Item(kind, receipt, message.from_role,
                                  recipient_for(thread, index, quote, topic), topic,
                                  due_date(quote, message.sent_at, event_date=event_date)))
            elif delivery_evidence(quote):
                deliveries.append(receipt)
    return items, deliveries


def artifact(topic: str, quote: str) -> set[str]:
    pattern = ARTIFACTS.get(topic)
    if pattern is None:
        return set()
    equivalents = {
        "po": "purchase order", "wire": "payment", "paid": "payment",
        "agreement": "contract", "signature": "signed", "redlines": "redline",
        "briefing": "brief", "cut": "draft", "rough cut": "draft", "first cut": "draft",
        "preview": "draft", "edit": "draft", "videos": "video", "revised": "revision",
        "revisions": "revision", "script outline": "outline", "key messages": "talking points",
        "rate": "fee", "exclusive": "exclusivity", "licence": "license",
    }
    words = {equivalents.get(word, word) for word in re.findall(pattern, quote.lower())}
    if topic == "content":
        numbered = {f"video {NUMBER_WORDS.get(number, number)}"
                    for match in NUMBERED_VIDEO.finditer(quote.lower())
                    for number in re.findall(rf"\b(?:{NUMBER})\b", match[1])}
        if numbered or len(words) > 1:
            words.discard("video")
        return words | numbered
    return words


def targets(quote: str, topic: str) -> set[str]:
    if topic == "reply" and TRACKING_CONDITION.search(quote):
        return {"tracking"}
    if SHIPMENT.search(quote) and topic == "reply":
        parcel = SHIPMENT_OBJECT.search(quote) or SHIPMENT_SUBJECT.search(quote)
        return {f"shipment: {parcel['object'].lower()}"} if parcel else {"shipment"}
    if GO_LIVE.search(quote) and topic == "reply":
        return {"go-live"}
    words = artifact(topic, quote)
    if topic in ("brief", "legal") and re.search(r"\band(?: the)?\b|\balong with\b", quote, re.I):
        words |= artifact("brief", quote) | artifact("reply", quote)
        words.discard("signed")
    if "invoice" in words:
        words -= {"deposit", "payment"}
    return words - {"signed"} if "contract" in words else words


def item_targets(item: Item, thread: Thread) -> set[str]:
    quote = item.receipt.quote
    if item.kind == "commitment":
        quote = CONDITION.split(quote, maxsplit=1)[0]
    words = targets(quote, item.topic)
    if words == {"shipment"} and item.kind == "commitment":
        index = item.receipt.message_index
        for message in reversed(thread.messages[max(0, index - 3):index]):
            if message.from_role != item.actor:
                continue
            for previous, _, _ in reversed(list(clauses(message.body))):
                parcels = targets(previous, "reply")
                if any(parcel.startswith("shipment: ") for parcel in parcels):
                    return parcels
    if not words and item.topic == "terms" and COUNTER_OFFER.search(quote):
        words = targets(nearby_context(thread, item.receipt, terms_request=True), item.topic)
    if not words and (CONTEXT_REFERENCE.search(quote) or FUTURE_REPLY.search(quote)):
        words = targets(nearby_context(thread, item.receipt), item.topic)
    return words


def matched_targets(expected: set[str], supplied: set[str]) -> set[str]:
    # Numbered installments and their unnumbered product are different levels of detail.
    matched = expected & supplied
    if "video" in expected and any(word.startswith("video ") for word in supplied):
        matched.add("video")
    return matched


def addresses(item: Item, delivery: Receipt, thread: Thread, expected: set[str]) -> set[str]:
    message = thread.messages[delivery.message_index]
    if message.sent_at < thread.messages[item.receipt.message_index].sent_at:
        return set()
    if delivery.message_index <= item.receipt.message_index:
        return set()
    acknowledgment = ACKNOWLEDGMENT.search(delivery.quote)
    if message.from_role == item.owner and acknowledgment and item.kind == "commitment":
        return set()
    if message.from_role != item.owner and not (
            message.from_role == item.recipient and item.kind == "commitment" and acknowledgment):
        return set()
    quote = item.receipt.quote
    answer = delivery.quote
    requires_signature = item.topic == "legal" and SIGNED.search(quote)
    supplied = targets(answer, item.topic)
    if item.topic in ("brief", "legal"):
        supplied |= (artifact("reply", answer) | artifact("brief", answer)) & expected
    if requires_signature:
        legal_targets = (artifact("legal", quote) - {"signed", "legal"}) or {"contract", "signed"}
        if not SIGNED.search(answer):
            supplied -= legal_targets
        elif supplied <= {"signed"} and HANDOFF.search(answer):
            return expected & legal_targets
    if expected and supplied:
        if (not is_answer_action(quote) and not HANDOFF.search(answer)
                and not (item.topic == "legal" and SIGNED.search(quote) and SIGNED.search(answer))
                and not (item.topic == "reply" and re.search(r"\b(?:is|are)\b", answer, re.I))):
            return set()
        return matched_targets(expected, supplied)
    if item.kind == "request" and is_answer_action(quote):
        if (SIMPLE_ANSWER.search(answer) and topic_for(answer) in ("reply", item.topic)) or (
                re.match(r"^not yet\b", answer, re.I) and re.search(r"\baccepts?\b", quote, re.I)):
            return expected or {""}
        if re.search(r"\b(?:review|changes)\b", quote, re.I) and re.search(r"\bchanges\s*:", answer, re.I):
            return expected or {""}
        if not supplied and re.search(r"\b(?:both|all)\b.*\b(?:fine|good|approved)\b", answer, re.I):
            return expected or {""}
    if not expected and item.topic == "reply" and topic_for(answer) == "reply":
        if SIMPLE_ANSWER.search(answer) or REPLY_EVIDENCE.search(answer):
            return {""}
    return set()


def same_obligation(
    left: Item, right: Item, left_targets: set[str], right_targets: set[str],
) -> bool:
    if left.owner != right.owner or not left_targets or left_targets != right_targets:
        return False
    # An interim answer or escalation can coexist with the substantive ask.
    if any(item.kind == "commitment" and not COUNTER_OFFER.search(item.receipt.quote)
           and (is_answer_action(item.receipt.quote) or FUTURE_REPLY.search(item.receipt.quote))
           for item in (left, right)):
        return False
    if left.kind == right.kind == "request" and is_answer_action(left.receipt.quote) != is_answer_action(right.receipt.quote):
        return False
    return True


def prefer_receipt(item: Item, prior: Item) -> bool:
    if item.receipt.source != prior.receipt.source:
        return item.receipt.source == "rules"
    if bool(item.due_date) != bool(prior.due_date):
        return item.due_date is not None
    if item.kind != prior.kind:
        return item.kind == "commitment"
    if item.kind == "request":
        return item.due_date == prior.due_date and "?" in item.receipt.quote and "?" not in prior.receipt.quote
    return bool(item.due_date and item.due_date != prior.due_date
                and not re.search(r"\b(?:this|next) week\b", item.receipt.quote, re.I))


def merge_open(items: list[tuple[Item, set[str]]]) -> list[tuple[tuple[int, int], Item]]:
    representatives: list[tuple[tuple[int, int], Item, set[str]]] = []
    for item, remaining in items:
        for index, (origin, prior, prior_remaining) in enumerate(representatives):
            if not same_obligation(prior, item, prior_remaining, remaining):
                continue
            if prefer_receipt(item, prior):
                if item.receipt.source != prior.receipt.source:
                    origin = receipt_order(item.receipt)
                representatives[index] = (origin, item, remaining)
            break
        else:
            representatives.append((receipt_order(item.receipt), item, remaining))
    return [(origin, item) for origin, item, _ in representatives]


def same_evidence(left: Item, right: Item) -> bool:
    a, b = left.receipt, right.receipt
    return (a.message_index == b.message_index and left.kind == right.kind
            and left.actor == right.actor
            and (a.start <= b.start < b.end <= a.end or b.start <= a.start < a.end <= b.end))


def containing_clause(thread: Thread, receipt: Receipt) -> str:
    body = thread.messages[receipt.message_index].body
    return next((quote for quote, start, end in clauses(body)
                 if start <= receipt.start < receipt.end <= end), receipt.quote)


def build_ledger(thread: Thread, model_items: list | None = None,
                 model_deliveries: list | None = None) -> tuple[list[Item], Verification]:
    audit = Verification()
    rule_items, deliveries = proposals(thread)
    items = []
    for item in rule_items:
        if receipt := verify_receipt(thread, item.receipt, audit):
            items.append(replace(item, receipt=receipt))
    for index, message in enumerate(thread.messages):
        relay = department_relay(message)
        if relay is None:
            continue
        left, right, sent, topic = relay
        if sent < thread.messages[0].sent_at.date():
            continue
        for quote, start, end in clauses(message.body[left:right]):
            if topic_for(quote) != topic or action_kind(quote) != "commitment":
                continue
            receipt = Receipt(index, quote, left + start, left + end)
            if verified := verify_receipt(thread, receipt, audit, relayed_span=(left, right)):
                recipient = recipient_for(thread, index, quote, topic)
                due = due_date(quote, datetime.combine(sent, message.sent_at.timetz()))
                items.append(Item("commitment", verified, message.from_role, recipient, topic, due))

    for row in model_items or ():
        if not isinstance(row, dict):
            row = {}
        if isinstance(row.get("fulfillment"), dict):
            deliveries.append(model_receipt(row["fulfillment"]))
        receipt = verify_receipt(thread, model_receipt(row), audit)
        if receipt is None:
            continue
        actor = thread.messages[receipt.message_index].from_role
        kind = row.get("kind")
        if kind not in ("commitment", "request"):
            audit.dropped.append({"source": "llm", "message_index": receipt.message_index,
                                  "quote": receipt.quote, "reason": "Invalid item kind"})
            continue
        context = containing_clause(thread, receipt)
        if kind != action_kind(context) and not (
                kind == "commitment" and REPORTED_COMMITMENT.match(context)):
            continue
        topic = action_topic(thread, receipt)
        model_topic = row.get("topic")
        if topic == "reply" and isinstance(model_topic, str) and model_topic in TOPICS:
            topic = model_topic
        recipient = recipient_for(thread, receipt.message_index, receipt.quote, topic)
        if recipient == "none" and row.get("recipient") in ROLES and row["recipient"] != actor:
            recipient = row["recipient"]
        candidate = Item(kind, receipt, actor, recipient, topic,
                         due_date(receipt.quote, thread.messages[receipt.message_index].sent_at))
        if not any(same_evidence(candidate, item) for item in items):
            items.append(candidate)

    deliveries += [model_receipt(row if isinstance(row, dict) else {})
                   for row in model_deliveries or ()]
    verified = []
    for candidate in deliveries:
        receipt = verify_receipt(thread, candidate, audit)
        if receipt and delivery_evidence(receipt.quote) and (
                receipt.source == "rules" or delivery_evidence(containing_clause(thread, receipt))):
            verified.append(receipt)
    verified.sort(key=receipt_order)
    closed = []
    outstanding = []
    for item in sorted(items, key=lambda item: receipt_order(item.receipt)):
        remaining = item_targets(item, thread) or {""}
        for receipt in verified:
            remaining -= addresses(item, receipt, thread, remaining - {""})
            if not remaining:
                closed.append((receipt_order(item.receipt), replace(item, fulfillment=receipt)))
                break
        else:
            outstanding.append((item, remaining - {""}))
    shipments: dict[str, set[str]] = {}
    for item, remaining in outstanding:
        shipments.setdefault(item.owner, set()).update(target for target in remaining if target.startswith("shipment"))
    outstanding = [(item, remaining) for item, remaining in outstanding
                   if not waits_for_shipment(item, shipments.get(item.owner, set()))]
    ordered = sorted(closed + merge_open(outstanding), key=lambda entry: entry[0])
    return [item for _, item in ordered], audit


def receipt_order(receipt: Receipt) -> tuple[int, int]:
    return receipt.message_index, receipt.start


def waits_for_shipment(item: Item, shipments: set[str]) -> bool:
    condition = TRACKING_CONDITION.search(item.receipt.quote)
    if not shipments or not condition:
        return False
    parcel = SHIPMENT_SUBJECT.search(condition["trigger"])
    return parcel is None or any(target.endswith(" " + parcel["object"].lower()) for target in shipments)


def model_receipt(row: dict) -> Receipt:
    index, quote = row.get("message_index"), row.get("quote")
    start, end = row.get("start"), row.get("end")
    return Receipt(index if type(index) is int else -1, quote if isinstance(quote, str) else "",
                   start if type(start) is int else -1, end if type(end) is int else -1, "llm")
