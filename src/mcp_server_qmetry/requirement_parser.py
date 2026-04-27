"""Requirement parser module for extracting requirements from Confluence content."""

import re
import logging
from dataclasses import dataclass, field
from typing import List
from html.parser import HTMLParser

from mcp_server_qmetry.config import settings

logger = logging.getLogger(__name__)


@dataclass
class Requirement:
    """Data class representing a single requirement."""

    id: str
    title: str
    description: str
    acceptance_criteria: List[str] = field(default_factory=list)
    priority_hint: str = "P2"  # Default to MEDIUM
    raw_text: str = ""


class HTMLStripper(HTMLParser):
    """HTML parser to strip tags and extract text."""

    def __init__(self):
        """Initialize the HTML stripper."""
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text = []

    def handle_data(self, data: str) -> None:
        """Handle text data from HTML."""
        self.text.append(data)

    def get_text(self) -> str:
        """Return the stripped text."""
        return "".join(self.text).strip()


class RequirementParser:
    """Parser for extracting requirements from Confluence content."""

    # Priority keywords mapping
    PRIORITY_KEYWORDS = {
        "critical": "P0",
        "blocker": "P0",
        "highest": "P0",
        "urgent": "P0",
        "must": "P0",
        "high": "P1",
        "important": "P1",
        "should": "P1",
        "regression": "P1",
        "medium": "P2",
        "moderate": "P2",
        "normal": "P2",
        "nice_to_have": "P2",
        "can": "P2",
        "low": "P3",
        "minor": "P3",
        "trivial": "P3",
        "optional": "P3",
    }

    # Pattern for structured format detection
    STRUCTURED_PATTERNS = {
        "requirement": r"(?:^|\n)\s*Requirement\s*[:=]\s*(.+?)(?=\n|$)",
        "acceptance_criteria": r"(?:^|\n)\s*Acceptance\s+Criteria?\s*[:=]\s*(.+?)(?=\n|$)",
        "given_when_then": r"(?:Given|When|Then):\s*(.+?)(?=\n|$)",
    }

    def __init__(self, debug: bool = False):
        """Initialize the requirement parser.

        Args:
            debug: Enable debug logging
        """
        self.debug = debug or settings.debug
        if self.debug:
            logger.setLevel(logging.DEBUG)

    async def parse_raw_content(self, html_content: str) -> List[Requirement]:
        """Extract requirements from raw Confluence page content.

        Parses text-based content with line breaks, assuming each logical block
        or paragraph may contain a requirement.

        Args:
            html_content: Raw HTML content from Confluence page

        Returns:
            List of Requirement objects extracted from raw content
        """
        if not html_content or not html_content.strip():
            if self.debug:
                logger.debug("Empty content provided to parse_raw_content")
            return []

        # Strip HTML tags to get plain text
        stripped_text = self._strip_html(html_content)
        if self.debug:
            logger.debug(f"Stripped text length: {len(stripped_text)}")

        requirements = []
        req_id = 1

        # Split by paragraphs or major line breaks
        paragraphs = re.split(r"\n\s*\n+", stripped_text)

        for para in paragraphs:
            para = para.strip()
            if not para or len(para) < 10:
                continue

            # Try to identify requirements by common indicators
            lines = [line.strip() for line in para.split("\n") if line.strip()]

            if self._looks_like_requirement(para):
                # Extract title (first line or first sentence)
                title = lines[0] if lines else "Untitled Requirement"
                title = self._sanitize_title(title)

                # Description is remaining content
                description = " ".join(lines[1:]) if len(lines) > 1 else title

                # Extract acceptance criteria (lines starting with bullet points)
                acceptance_criteria = self._extract_bullet_points(para)

                # Extract priority hint
                priority = await self.extract_priority_hint(para)

                req = Requirement(
                    id=f"REQ-RAW-{req_id:04d}",
                    title=title,
                    description=description,
                    acceptance_criteria=acceptance_criteria,
                    priority_hint=priority,
                    raw_text=para,
                )
                requirements.append(req)
                req_id += 1
                if self.debug:
                    logger.debug(f"Parsed raw requirement: {req.id}")

        if self.debug:
            logger.debug(f"Parsed {len(requirements)} raw requirements")
        return requirements

    async def parse_structured_format(self, html_content: str) -> List[Requirement]:
        """Extract requirements from structured format.

        Looks for patterns like:
        - Requirement: ...
        - Acceptance Criteria: ...
        - Given/When/Then statements

        Args:
            html_content: Raw HTML content from Confluence page

        Returns:
            List of Requirement objects extracted from structured content
        """
        if not html_content or not html_content.strip():
            if self.debug:
                logger.debug("Empty content provided to parse_structured_format")
            return []

        # Strip HTML tags
        stripped_text = self._strip_html(html_content)
        if self.debug:
            logger.debug(f"Stripped text length: {len(stripped_text)}")

        requirements = []

        # Split by requirement markers to get individual blocks
        parts = re.split(r"Requirement\s*[:=]\s*", stripped_text, flags=re.MULTILINE | re.IGNORECASE)

        req_id = 1
        # Skip the first part (before any "Requirement:" marker)
        for part in parts[1:]:
            if not part.strip():
                continue
            
            requirement_block = part

            # Extract title (first line or sentence)
            lines = requirement_block.strip().split("\n")
            title = lines[0].strip()
            title = self._sanitize_title(title)

            # Extract description - look for "Description:" marker
            desc_match = re.search(
                r"Description\s*[:=]\s*(.+?)(?=\n(?:Acceptance|Priority)|$)",
                requirement_block,
                re.IGNORECASE | re.DOTALL
            )
            if desc_match:
                description = desc_match.group(1).strip()
            else:
                # Fall back to second line
                description = " ".join([line.strip() for line in lines[1:3]]).strip()
                if not description:
                    description = title

            # Extract acceptance criteria from various patterns
            acceptance_criteria = []

            # Pattern 1: "Acceptance Criteria:" section
            ac_match = re.search(
                r"Acceptance\s+Criteria?\s*[:=]\s*(.+?)(?=\n(?:Priority|$))",
                requirement_block,
                re.IGNORECASE | re.DOTALL,
            )
            if ac_match:
                ac_text = ac_match.group(1)
                criteria = self._extract_bullet_points(ac_text)
                acceptance_criteria.extend(criteria)

            # Pattern 2: Given/When/Then structure
            gwt_matches = re.findall(
                r"(Given|When|Then):\s*(.+?)(?=\n(?:Given|When|Then):|$)",
                requirement_block,
                re.MULTILINE,
            )
            if gwt_matches:
                for keyword, statement in gwt_matches:
                    acceptance_criteria.append(f"{keyword}: {statement.strip()}")

            # Extract priority
            priority = await self.extract_priority_hint(requirement_block)

            req = Requirement(
                id=f"REQ-STRUCT-{req_id:04d}",
                title=title,
                description=description,
                acceptance_criteria=acceptance_criteria,
                priority_hint=priority,
                raw_text=requirement_block,
            )
            requirements.append(req)
            req_id += 1
            if self.debug:
                logger.debug(f"Parsed structured requirement: {req.id}")

        if self.debug:
            logger.debug(f"Parsed {len(requirements)} structured requirements")
        return requirements

    async def detect_format(self, html_content: str) -> str:
        """Detect whether content uses raw or structured format.

        Looks for structured indicators like "Requirement:", "Acceptance Criteria:",
        or "Given/When/Then" patterns. If found, returns "structured", otherwise "raw".

        Args:
            html_content: Raw HTML content from Confluence page

        Returns:
            Either "structured" or "raw"
        """
        if not html_content or not html_content.strip():
            return "raw"

        stripped = self._strip_html(html_content)

        # Check for structured format indicators (case-insensitive)
        structured_indicators = [
            r"requirement\s*[:=]",
            r"acceptance\s+criteria?\s*[:=]",
            r"\b(?:given|when|then)\s",  # Given/When/Then with or without colon
        ]

        for pattern in structured_indicators:
            if re.search(pattern, stripped, re.IGNORECASE):
                if self.debug:
                    logger.debug(f"Detected structured format (pattern: {pattern})")
                return "structured"

        if self.debug:
            logger.debug("Detected raw format")
        return "raw"

    async def extract_priority_hint(self, requirement_text: str) -> str:
        """Extract priority level from requirement text based on keywords.

        Searches for priority keywords (CRITICAL, HIGH, MEDIUM, LOW) and returns
        corresponding priority levels (P0, P1, P2, P3).

        Args:
            requirement_text: Text containing potential priority keywords

        Returns:
            Priority level string (P0, P1, P2, or P3)
        """
        if not requirement_text or not requirement_text.strip():
            return "P2"

        text_lower = requirement_text.lower()

        # Check priorities in order (P0, P1, P2, P3)
        # This ensures that if multiple priorities are found, the highest is returned
        p0_keywords = ["critical", "blocker", "highest", "urgent"]
        p1_keywords = ["high", "important", "should", "regression"]
        p2_keywords = ["medium", "moderate", "normal", "nice_to_have"]
        p3_keywords = ["low", "minor", "trivial", "optional"]

        # Check for explicit priority patterns first (e.g., "Priority: HIGH")
        priority_match = re.search(r"priority\s*[:=]\s*(\w+)", text_lower, re.IGNORECASE)
        if priority_match:
            priority_word = priority_match.group(1).lower()
            if priority_word in p0_keywords:
                return "P0"
            elif priority_word in p1_keywords:
                return "P1"
            elif priority_word in p2_keywords:
                return "P2"
            elif priority_word in p3_keywords:
                return "P3"

        # Fall back to checking anywhere in the text
        for keyword in p0_keywords:
            if keyword in text_lower:
                if self.debug:
                    logger.debug(f"Detected priority P0 from keyword: {keyword}")
                return "P0"

        for keyword in p1_keywords:
            if keyword in text_lower:
                if self.debug:
                    logger.debug(f"Detected priority P1 from keyword: {keyword}")
                return "P1"

        for keyword in p2_keywords:
            if keyword in text_lower:
                if self.debug:
                    logger.debug(f"Detected priority P2 from keyword: {keyword}")
                return "P2"

        for keyword in p3_keywords:
            if keyword in text_lower:
                if self.debug:
                    logger.debug(f"Detected priority P3 from keyword: {keyword}")
                return "P3"

        # Default to medium priority
        if self.debug:
            logger.debug("No priority keyword found, defaulting to P2")
        return "P2"

    async def parse(self, html_content: str) -> List[Requirement]:
        """Auto-detect format and parse requirements accordingly.

        Detects whether content is in raw or structured format and calls
        the appropriate parser.

        Args:
            html_content: Raw HTML content from Confluence page

        Returns:
            List of Requirement objects extracted from the content
        """
        if not html_content or not html_content.strip():
            if self.debug:
                logger.debug("Empty content provided to parse")
            return []

        try:
            format_type = await self.detect_format(html_content)

            if format_type == "structured":
                return await self.parse_structured_format(html_content)
            else:
                return await self.parse_raw_content(html_content)

        except Exception as e:
            logger.error(f"Error parsing requirements: {e}")
            return []

    # Private helper methods

    def _strip_html(self, html_content: str) -> str:
        """Strip HTML tags from content.

        Args:
            html_content: HTML content to strip

        Returns:
            Plain text content
        """
        try:
            stripper = HTMLStripper()
            stripper.feed(html_content)
            return stripper.get_text()
        except Exception as e:
            if self.debug:
                logger.debug(f"Error stripping HTML: {e}")
            return html_content

    def _sanitize_title(self, title: str) -> str:
        """Remove unwanted characters and clean up title.

        Args:
            title: Raw title text

        Returns:
            Cleaned title
        """
        # Remove leading symbols and numbers
        title = re.sub(r"^[\d\-\*•\.]+\s*", "", title)
        # Remove multiple spaces
        title = re.sub(r"\s+", " ", title)
        # Remove trailing punctuation except for question marks
        title = re.sub(r"[\.,:;]+$", "", title)
        return title.strip()

    def _extract_bullet_points(self, text: str) -> List[str]:
        """Extract bullet points from text.

        Args:
            text: Text potentially containing bullet points

        Returns:
            List of bullet point texts
        """
        # Match various bullet point formats
        bullet_patterns = [
            r"[\*•\-]\s+(.+?)(?=[\*•\-]\s|\n[A-Z]|\Z)",  # Dashes, asterisks, bullets
            r"^\d+\.\s+(.+?)(?=\n\d+\.|\Z)",  # Numbered list
        ]

        bullets = []
        for pattern in bullet_patterns:
            matches = re.findall(pattern, text, re.MULTILINE | re.DOTALL)
            for match in matches:
                cleaned = match.strip().replace("\n", " ")
                if len(cleaned) > 5:  # Ignore very short lines
                    bullets.append(cleaned)

        return bullets

    def _looks_like_requirement(self, text: str) -> bool:
        """Heuristically determine if text represents a requirement.

        Args:
            text: Text to evaluate

        Returns:
            True if text appears to be a requirement
        """
        # Too short to be meaningful
        if len(text) < 15:
            return False

        # Check for common requirement keywords
        keywords = [
            "should",
            "must",
            "shall",
            "can",
            "able to",
            "requirement",
            "feature",
            "user",
            "api",
            "system",
        ]
        text_lower = text.lower()
        return any(kw in text_lower for kw in keywords)
