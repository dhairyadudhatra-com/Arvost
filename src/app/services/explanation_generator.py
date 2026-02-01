"""Explanation generator using template engine and optional LLM."""
from typing import Optional, List, Dict, Any, Tuple
import requests
from app.services.template_engine import TemplateEngine
from app.utils.logger import logger
from app.config import settings


class ExplanationGenerator:
    """Generates explanations using template engine only."""
    
    def __init__(self):
        """Initialize explanation generator."""
        self.template_engine = TemplateEngine()
        self.llm_enabled = bool(settings.llm_api_key)
    
    def generate_explanation(
        self,
        position_fen: str,
        move: str,
        patterns: List[Dict[str, Any]],
        evaluation_delta: float,
        move_quality: str,
        evaluation: float,
        best_move: Optional[str] = None,
        alternatives: Optional[List[Dict[str, Any]]] = None,
        pv: Optional[List[str]] = None,
        avg_elo: Optional[int] = None,
        material_balance: Optional[Dict[str, Any]] = None,
        material_change: Optional[Dict[str, Any]] = None,
    ) -> tuple[str, str]:
        """
        Generate explanation for a move using template engine.
        
        Args:
            position_fen: FEN string of the position (unused, kept for API compatibility)
            move: Move in SAN notation
            patterns: List of detected patterns
            evaluation_delta: Change in evaluation
            move_quality: Move quality classification
            evaluation: Position evaluation (unused, kept for API compatibility)
            best_move: Best move according to engine
            
        Returns:
            Tuple of (explanation_text, source) where source is always "template"
        """
        # Try LLM if configured, otherwise fall back to templates
        if self.llm_enabled:
            explanation = self._generate_llm_explanation(
                position_fen=position_fen,
                move=move,
                patterns=patterns,
                evaluation_delta=evaluation_delta,
                move_quality=move_quality,
                evaluation=evaluation,
                best_move=best_move,
                alternatives=alternatives or [],
                pv=pv or [],
                avg_elo=avg_elo,
                material_balance=material_balance or {},
                material_change=material_change or {},
            )
            if explanation:
                logger.debug(f"Generated LLM explanation for move {move}")
                return explanation, "llm"

        # Use template engine (fallback)
        skill_level = self._rating_to_template_level(avg_elo)
        explanation = self.template_engine.generate_explanation(
            move=move,
            patterns=patterns,
            evaluation_delta=evaluation_delta,
            move_quality=move_quality,
            best_move=best_move,
            skill_level=skill_level,
        )

        logger.debug(f"Generated template explanation for move {move}")
        return explanation, "template"

    def _rating_to_tier(self, avg_elo: Optional[int]) -> Tuple[str, str]:
        """
        Map average Elo to tier label and detail guidance.
        """
        if avg_elo is None:
            return "unknown", "Explain clearly with concrete consequences."
        if avg_elo < 1000:
            return "tier1_beginner", "Use simple language, name pieces and squares, explain immediate threats."
        if avg_elo < 1400:
            return "tier2_novice", "Use basic tactics and short variations; avoid advanced jargon."
        if avg_elo < 1800:
            return "tier3_intermediate", "Include positional ideas and short concrete lines."
        return "tier4_advanced", "Include deeper tactical/positional reasoning and compact variations."

    def _rating_to_template_level(self, avg_elo: Optional[int]) -> Optional[str]:
        """
        Map rating to template skill level (beginner/intermediate/advanced).
        """
        if avg_elo is None:
            return None
        if avg_elo < 1000:
            return "beginner"
        if avg_elo < 1800:
            return "intermediate"
        return "advanced"

    def _generate_llm_explanation(
        self,
        position_fen: str,
        move: str,
        patterns: List[Dict[str, Any]],
        evaluation_delta: float,
        move_quality: str,
        evaluation: float,
        best_move: Optional[str],
        alternatives: List[Dict[str, Any]],
        pv: List[str],
        avg_elo: Optional[int],
        material_balance: Dict[str, Any],
        material_change: Dict[str, Any],
    ) -> Optional[str]:
        tier_label, tier_guidance = self._rating_to_tier(avg_elo)

        payload = {
            "fen": position_fen,
            "move": move,
            "move_quality": move_quality,
            "evaluation_after": evaluation,
            "evaluation_delta": evaluation_delta,
            "best_move": best_move,
            "alternatives": alternatives,
            "pv": pv,
            "patterns": patterns,
            "material_balance": material_balance,
            "material_change": material_change,
            "avg_elo": avg_elo,
            "tier": tier_label,
        }

        system_prompt = (
            "You are a chess coach. Produce a concrete, human explanation of the move. "
            "Avoid vague phrases like 'loses material' without stating what is lost and why. "
            "Always mention the key consequence in plain terms (e.g., which piece is hanging, "
            "forced capture, or tactic). Keep it concise (2-5 sentences)."
        )
        user_prompt = (
            f"Player tier: {tier_label}. Guidance: {tier_guidance}\n"
            f"Context: {payload}\n"
            "Explain what happens after the move, why it is good/bad, and if relevant, "
            "show a short concrete line from the PV (2-4 ply)."
        )

        try:
            response = requests.post(
                f"{settings.llm_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "temperature": settings.llm_temperature,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=settings.llm_timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content")
            if content:
                return content.strip()
        except Exception as e:
            logger.warning(f"LLM explanation failed, falling back to template: {e}")

        return None

