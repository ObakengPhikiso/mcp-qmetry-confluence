"""Test case generator that converts requirements into test cases."""

import logging
import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Dict

from mcp_server_qmetry.config import settings
from mcp_server_qmetry.requirement_parser import Requirement

logger = logging.getLogger(__name__)


@dataclass
class TestStep:
    """Represents a single step in a test case."""

    step_number: int
    description: str
    expected_result: str


@dataclass
class TestCase:
    """Represents a test case with multiple test steps."""

    title: str
    description: str
    steps: List[TestStep]
    priority: str  # "P0", "P1", "P2", "P3"
    source_requirement_ids: List[str] = field(default_factory=list)
    confluence_link: str = ""


class TestCaseGenerator:
    """Generate test cases from requirements using template-based rules."""

    def __init__(self, debug: bool = False):
        """Initialize the test case generator.

        Args:
            debug: Enable debug logging for generation decisions
        """
        self.debug = debug or settings.debug

    async def generate_test_cases(
        self, requirements: List[Requirement], combine_threshold: int = 3
    ) -> List[TestCase]:
        """Convert requirements to test cases with flexible scoping.

        Args:
            requirements: List of requirement objects
            combine_threshold: Maximum requirements to combine into one test case

        Returns:
            List of TestCase objects
        """
        if not requirements:
            return []

        test_cases: List[TestCase] = []
        processed_indices: set[int] = set()

        for i, req in enumerate(requirements):
            if i in processed_indices:
                continue

            combined_reqs = [req]
            combined_indices = [i]

            # Try to combine with subsequent requirements
            if i + 1 < len(requirements):
                for j in range(i + 1, min(i + combine_threshold, len(requirements))):
                    if j not in processed_indices:
                        should_combine = await self.should_combine_requirements(
                            requirements[i], requirements[j]
                        )
                        if should_combine and len(combined_reqs) < combine_threshold:
                            combined_reqs.append(requirements[j])
                            combined_indices.append(j)

            # Generate test case for combined requirements
            test_case = await self._generate_from_requirements(combined_reqs)
            test_cases.append(test_case)

            # Mark as processed
            for idx in combined_indices:
                processed_indices.add(idx)

            if self.debug:
                logger.debug(
                    f"Generated test case: {test_case.title} "
                    f"(combining {len(combined_reqs)} requirement(s))"
                )

        return test_cases

    async def assign_priority(
        self, test_case: TestCase, complexity_multiplier: float = 1.0
    ) -> str:
        """Assign/override priority based on multiple factors.

        Rules:
        1. Start with test_case.priority (from requirement)
        2. Check test_case.title/description for criticality keywords:
           - "critical", "urgent", "must", "blocker" → bump to P0
           - "important", "high" → bump to P1 (unless already P0)
           - "regression" → keep P1 minimum
        3. Check complexity: if step count > 5:
           - If P3 → bump to P2
           - If P2 → bump to P1
        4. Return final priority

        Args:
            test_case: TestCase to assign priority for
            complexity_multiplier: Multiplier based on step count (steps / 5.0)

        Returns:
            Final priority string (P0, P1, P2, or P3)
        """
        current_priority = test_case.priority

        # Extract searchable text from title and description
        search_text = (
            (test_case.title or "") + " " + (test_case.description or "")
        ).lower()

        # Rule 2: Check for criticality keywords in title/description
        critical_keywords = {"critical", "urgent", "must", "blocker"}
        important_keywords = {"important", "high"}
        regression_keywords = {"regression"}

        if any(kw in search_text for kw in critical_keywords):
            if self.debug:
                logger.debug(
                    f"Priority bumped to P0 due to critical keyword in: {test_case.title}"
                )
            current_priority = "P0"
        elif any(kw in search_text for kw in important_keywords):
            if current_priority != "P0":
                if self.debug:
                    logger.debug(
                        f"Priority bumped to P1 due to important keyword in: {test_case.title}"
                    )
                current_priority = "P1"
        elif any(kw in search_text for kw in regression_keywords):
            # Regression should be at least P1
            if current_priority in ("P2", "P3"):
                if self.debug:
                    logger.debug(
                        f"Priority bumped to P1 due to regression keyword in: {test_case.title}"
                    )
                current_priority = "P1"

        # Rule 3: Check complexity based on step count
        step_count = len(test_case.steps) if test_case.steps else 1

        # Apply complexity-based bumping: P3 → P2 if step_count > 5
        if step_count > 5 and current_priority == "P3":
            if self.debug:
                logger.debug(
                    f"Priority bumped P3→P2 due to high complexity ({step_count} steps) in: {test_case.title}"
                )
            current_priority = "P2"

        # Apply complexity-based bumping: P2 → P1 if step_count > 7
        if step_count > 7 and current_priority == "P2":
            if self.debug:
                logger.debug(
                    f"Priority bumped P2→P1 due to very high complexity ({step_count} steps) in: {test_case.title}"
                )
            current_priority = "P1"

        # Rule 4: Never downgrade from P0 (already handled by conditional checks)

        return current_priority

    async def should_combine_requirements(
        self, req1: Requirement, req2: Requirement
    ) -> bool:
        """Determine if two requirements should be combined into one test case.

        Considers:
        - Keyword overlap in titles/descriptions (>70%)
        - Sequential/dependent flow
        - Related acceptance criteria

        Args:
            req1: First requirement
            req2: Second requirement

        Returns:
            True if requirements should be combined
        """
        # Get titles and descriptions
        title1 = getattr(req1, "title", "").lower()
        title2 = getattr(req2, "title", "").lower()
        desc1 = getattr(req1, "description", "").lower()
        desc2 = getattr(req2, "description", "").lower()

        # Check title similarity using keyword overlap
        if title1 and title2:
            similarity = self._calculate_keyword_overlap(title1, title2)
            if similarity > 0.7:
                if self.debug:
                    logger.debug(
                        f"Combining based on title similarity ({similarity:.2%}): "
                        f"{title1} + {title2}"
                    )
                return True

        # Check if descriptions reference each other (sequential flow)
        if desc1 and desc2:
            if self._descriptions_reference_each_other(desc1, desc2):
                if self.debug:
                    logger.debug("Combining based on sequential reference in descriptions")
                return True

        # Check if they have related acceptance criteria
        if self._have_related_criteria(req1, req2):
            if self.debug:
                logger.debug("Combining based on related acceptance criteria")
            return True

        return False

    async def generate_test_steps(self, requirement: Requirement) -> List[TestStep]:
        """Generate test steps from a single requirement using templates.

        Rules:
        - If "Given/When/Then" format: extract as steps
        - If bulleted list: convert each bullet to a step
        - Else: 1 step from description + 1 per acceptance criterion

        Args:
            requirement: A requirement object

        Returns:
            List of TestStep objects with proper numbering
        """
        description = getattr(requirement, "description", "")
        acceptance_criteria = getattr(requirement, "acceptance_criteria", [])

        if isinstance(acceptance_criteria, str):
            acceptance_criteria = [acceptance_criteria]

        steps: List[TestStep] = []
        step_number = 1

        # Check for Given/When/Then format
        gherkin_steps = self._extract_gherkin_steps(description)
        if gherkin_steps:
            for gherkin_step in gherkin_steps:
                step = TestStep(
                    step_number=step_number,
                    description=gherkin_step["description"],
                    expected_result=gherkin_step.get("expected_result", ""),
                )
                steps.append(step)
                step_number += 1
            return steps

        # Check for bulleted list format
        bulleted_steps = self._extract_bulleted_steps(description)
        if bulleted_steps:
            for bullet in bulleted_steps:
                step = TestStep(
                    step_number=step_number,
                    description=bullet,
                    expected_result="",
                )
                steps.append(step)
                step_number += 1

            # Add acceptance criteria as expected results
            for criterion in acceptance_criteria:
                if steps:
                    # Append to last step's expected result
                    steps[-1].expected_result += f"; {criterion}" if steps[-1].expected_result else criterion
                else:
                    step = TestStep(
                        step_number=step_number,
                        description="Verify acceptance criteria",
                        expected_result=criterion,
                    )
                    steps.append(step)
                    step_number += 1
            return steps

        # Default: description as step + acceptance criteria
        if description:
            step = TestStep(
                step_number=step_number,
                description=description,
                expected_result="",
            )
            steps.append(step)
            step_number += 1

        for criterion in acceptance_criteria:
            step = TestStep(
                step_number=step_number,
                description=f"Verify: {criterion}",
                expected_result="Criterion satisfied",
            )
            steps.append(step)
            step_number += 1

        # Ensure at least one step
        if not steps:
            steps.append(
                TestStep(
                    step_number=1,
                    description="Execute test case",
                    expected_result="Test case passes",
                )
            )

        return steps

    async def map_to_qmetry_format(self, test_cases: List[TestCase]) -> List[Dict[str, Any]]:
        """Convert TestCase objects to Qmetry API schema.

        Qmetry expects:
        {
            "projectKey": str,
            "summary": str,
            "description": str,
            "testSteps": [{"step": str, "expectedResult": str}, ...],
            "priority": str (optional)
        }

        Args:
            test_cases: List of TestCase objects

        Returns:
            List of dictionaries in Qmetry API format
        """
        qmetry_test_cases: List[Dict[str, Any]] = []

        for test_case in test_cases:
            qmetry_case = {
                "summary": test_case.title,
                "description": test_case.description,
                "testSteps": [
                    {
                        "step": f"{step.step_number}. {step.description}",
                        "expectedResult": step.expected_result or "See step description",
                    }
                    for step in test_case.steps
                ],
            }

            # Add optional fields
            if test_case.priority:
                qmetry_case["priority"] = test_case.priority

            if test_case.confluence_link:
                qmetry_case["confluenceLink"] = test_case.confluence_link

            if test_case.source_requirement_ids:
                qmetry_case["sourceRequirements"] = test_case.source_requirement_ids

            qmetry_test_cases.append(qmetry_case)

        return qmetry_test_cases

    # Private helper methods

    def _calculate_keyword_overlap(self, str1: str, str2: str) -> float:
        """Calculate keyword overlap between two strings.

        Args:
            str1: First string
            str2: Second string

        Returns:
            Overlap ratio (0.0 to 1.0)
        """
        # Extract keywords (words longer than 3 chars)
        words1 = set(w for w in str1.split() if len(w) > 3)
        words2 = set(w for w in str2.split() if len(w) > 3)

        if not words1 or not words2:
            return 0.0

        overlap = len(words1 & words2)
        total = len(words1 | words2)

        return overlap / total if total > 0 else 0.0

    def _descriptions_reference_each_other(self, desc1: str, desc2: str) -> bool:
        """Check if descriptions reference each other (sequential flow).

        Args:
            desc1: First description
            desc2: Second description

        Returns:
            True if they appear to reference each other
        """
        # Look for keywords indicating flow
        flow_keywords = {
            "then", "after", "next", "following", "before", "previous",
            "subsequently", "result", "outcome", "leads to", "enables"
        }

        # Check if desc2 contains flow keywords that reference desc1 concepts
        desc1_words = set(w.lower() for w in desc1.split() if len(w) > 3)
        desc2_lower = desc2.lower()

        # Check for explicit flow indicators
        for keyword in flow_keywords:
            if keyword in desc2_lower:
                return True

        return False

    def _have_related_criteria(self, req1: Requirement, req2: Requirement) -> bool:
        """Check if requirements have related acceptance criteria.

        Args:
            req1: First requirement
            req2: Second requirement

        Returns:
            True if they have related criteria
        """
        criteria1 = getattr(req1, "acceptance_criteria", [])
        criteria2 = getattr(req2, "acceptance_criteria", [])

        if isinstance(criteria1, str):
            criteria1 = [criteria1]
        if isinstance(criteria2, str):
            criteria2 = [criteria2]

        if not criteria1 or not criteria2:
            return False

        # Check for keyword overlap in criteria
        for c1 in criteria1:
            for c2 in criteria2:
                similarity = self._calculate_keyword_overlap(
                    str(c1).lower(), str(c2).lower()
                )
                if similarity > 0.6:
                    return True

        return False

    def _extract_gherkin_steps(self, description: str) -> List[dict[str, str]]:
        """Extract Given/When/Then steps from description.

        Args:
            description: Requirement description

        Returns:
            List of extracted Gherkin steps
        """
        steps = []
        lines = description.split("\n")

        current_keyword = None
        current_description = None

        for line in lines:
            line = line.strip()

            # Check for Gherkin keywords
            if line.startswith(("Given ", "When ", "Then ", "And ")):
                # Save previous step
                if current_keyword and current_description:
                    steps.append({
                        "description": f"{current_keyword} {current_description}",
                        "expected_result": "",
                    })

                # Extract keyword and description
                parts = line.split(" ", 1)
                current_keyword = parts[0]
                current_description = parts[1] if len(parts) > 1 else ""

                # "Then" steps become expected results
                if current_keyword == "Then":
                    if steps:
                        steps[-1]["expected_result"] = current_description
                    current_keyword = None
                    current_description = None

        # Save last step
        if current_keyword and current_description:
            steps.append({
                "description": f"{current_keyword} {current_description}",
                "expected_result": "",
            })

        return steps

    def _extract_bulleted_steps(self, description: str) -> List[str]:
        """Extract bulleted list items from description.

        Args:
            description: Requirement description

        Returns:
            List of extracted bullet points
        """
        bullets = []
        lines = description.split("\n")

        for line in lines:
            stripped = line.strip()
            # Check for bullet point markers: -, *, •, or numbers
            if re.match(r"^[-*•]\s+", stripped):
                # Remove bullet marker
                bullet_text = re.sub(r"^[-*•]\s+", "", stripped)
                bullets.append(bullet_text)
            elif re.match(r"^\d+[\.\)]\s+", stripped):
                # Remove numbered marker
                bullet_text = re.sub(r"^\d+[\.\)]\s+", "", stripped)
                bullets.append(bullet_text)

        return bullets

    async def _generate_from_requirements(self, requirements: List[Requirement]) -> TestCase:
        """Generate a single test case from one or more requirements.

        Args:
            requirements: List of requirement objects (1 or more)

        Returns:
            A TestCase object
        """
        if len(requirements) == 1:
            req = requirements[0]
            title = getattr(req, "title", "Test Case")
            description = getattr(req, "description", "")
            priority = getattr(req, "priority_hint", "P2")
            confluence_link = getattr(req, "confluence_link", "")
            req_id = getattr(req, "id", "")

            steps = await self.generate_test_steps(req)

            test_case = TestCase(
                title=title[:80] if len(title) > 80 else title,
                description=description,
                steps=steps,
                priority=priority,
                source_requirement_ids=[req_id] if req_id else [],
                confluence_link=confluence_link,
            )

            # Apply priority assignment logic
            test_case.priority = await self.assign_priority(test_case)

            return test_case
        else:
            # Multiple requirements combined
            titles = [getattr(r, "title", "Test") for r in requirements]
            combined_title = " + ".join(titles[:2])  # Combine first 2 titles
            if len(titles) > 2:
                combined_title += f" (+ {len(titles) - 2} more)"
            combined_title = combined_title[:80]

            descriptions = [
                getattr(r, "description", "") for r in requirements
            ]
            combined_description = "\n".join(
                f"- {d}" for d in descriptions if d
            )

            # Use priority of first requirement
            priority = getattr(requirements[0], "priority_hint", "P2")

            # Collect all steps from combined requirements
            all_steps: List[TestStep] = []
            step_number = 1
            for req in requirements:
                steps = await self.generate_test_steps(req)
                for step in steps:
                    step.step_number = step_number
                    all_steps.append(step)
                    step_number += 1

            # Collect requirement IDs
            req_ids = [
                getattr(r, "id", "") for r in requirements
            ]
            req_ids = [rid for rid in req_ids if rid]

            # Use confluence link from first requirement
            confluence_link = getattr(requirements[0], "confluence_link", "")

            test_case = TestCase(
                title=combined_title,
                description=combined_description,
                steps=all_steps,
                priority=priority,
                source_requirement_ids=req_ids,
                confluence_link=confluence_link,
            )

            # Apply priority assignment logic
            test_case.priority = await self.assign_priority(test_case)

            return test_case
