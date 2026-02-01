"""Template engine for generating explanations from templates."""
import os
import re
from typing import Optional, Dict, Any, List
from pathlib import Path
from app.config import settings
from app.utils.logger import logger


class TemplateEngine:
    """Engine for generating explanations from templates with skill level support."""
    
    # Piece name mappings for better readability
    PIECE_NAMES = {
        'K': 'King', 'Q': 'Queen', 'R': 'Rook',
        'B': 'Bishop', 'N': 'Knight', 'P': 'Pawn',
        'k': 'king', 'q': 'queen', 'r': 'rook',
        'b': 'bishop', 'n': 'knight', 'p': 'pawn'
    }
    
    # Skill levels
    SKILL_LEVELS = ["beginner", "intermediate", "advanced"]
    
    def __init__(self, skill_level: Optional[str] = None):
        """
        Initialize template engine.
        
        Args:
            skill_level: Skill level for explanations (beginner/intermediate/advanced)
        """
        # Default templates directory
        self.templates_dir = Path(__file__).parent.parent.parent / "templates" / "explanations"
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        for category in ["tactical", "positional", "endgame"]:
            (self.templates_dir / category).mkdir(parents=True, exist_ok=True)
        
        # Set skill level
        self.skill_level = skill_level or settings.default_skill_level
        if self.skill_level not in self.SKILL_LEVELS:
            logger.warning(f"Invalid skill level {self.skill_level}, defaulting to intermediate")
            self.skill_level = "intermediate"
        
        # Cache for loaded templates
        self._template_cache: Dict[str, str] = {}
    
    def generate_explanation(
        self,
        move: str,
        patterns: List[Dict[str, Any]],
        evaluation_delta: float,
        move_quality: str,
        best_move: Optional[str] = None,
        skill_level: Optional[str] = None,
    ) -> str:
        """
        Generate explanation from templates.
        
        Args:
            move: Move in SAN notation
            patterns: List of detected patterns
            evaluation_delta: Change in evaluation
            move_quality: Move quality classification
            best_move: Best move according to engine
            skill_level: Override default skill level
            
        Returns:
            Generated explanation text
        """
        # Use provided skill level or default
        effective_skill_level = skill_level or self.skill_level
        
        # Select template based on patterns and skill level
        template = self._select_template(patterns, move_quality, effective_skill_level)
        
        # Extract variables from patterns
        variables = self._extract_variables(
            move=move,
            patterns=patterns,
            evaluation_delta=evaluation_delta,
            move_quality=move_quality,
            best_move=best_move,
        )
        
        # Fill template with variables
        explanation = self._fill_template(template, variables)
        
        return explanation
    
    def _select_template(
        self,
        patterns: List[Dict[str, Any]],
        move_quality: str,
        skill_level: str
    ) -> str:
        """
        Select appropriate template based on patterns, move quality, and skill level.
        
        Args:
            patterns: List of detected patterns
            move_quality: Move quality classification
            skill_level: Skill level for template selection
            
        Returns:
            Template string
        """
        # Try pattern-specific template first
        if patterns:
            primary_pattern = patterns[0]
            pattern_type = primary_pattern.get("type", "")
            category = primary_pattern.get("category", "")
            
            if pattern_type and category:
                # Try skill-level specific template first
                template_paths = [
                    self.templates_dir / category / f"{pattern_type}_{skill_level}.txt",
                    self.templates_dir / category / f"{pattern_type}.txt",
                ]
                
                for template_path in template_paths:
                    if template_path.exists():
                        try:
                            template = self._load_template(str(template_path))
                            if template:
                                return template
                        except Exception as e:
                            logger.warning(f"Failed to load template {template_path}: {e}")
        
        # Fallback to move quality template with skill level
        return self._get_default_template(move_quality, skill_level)
    
    def _load_template(self, template_path: str) -> Optional[str]:
        """
        Load template from file with caching.
        
        Args:
            template_path: Path to template file
            
        Returns:
            Template content or None if loading fails
        """
        # Check cache first
        if template_path in self._template_cache:
            return self._template_cache[template_path]
        
        try:
            template = Path(template_path).read_text(encoding="utf-8").strip()
            self._template_cache[template_path] = template
            return template
        except Exception as e:
            logger.error(f"Failed to load template from {template_path}: {e}")
            return None
    
    def _get_default_template(self, move_quality: str, skill_level: str) -> str:
        """
        Get default template based on move quality and skill level.
        
        Args:
            move_quality: Move quality classification
            skill_level: Skill level for template
            
        Returns:
            Default template string
        """
        # Base templates by move quality
        base_templates = {
            "brilliant": {
                "beginner": "This is a brilliant move! {move} creates a strong attack.",
                "intermediate": "This is a brilliant move! {move} demonstrates excellent tactical vision and creates multiple threats.",
                "advanced": "This is a brilliant move! {move} demonstrates deep tactical understanding, creating multiple threats and forcing the opponent into a difficult position."
            },
            "good": {
                "beginner": "This is a good move. {move} improves your position.",
                "intermediate": "This is a good move. {move} maintains a solid position and develops your pieces effectively.",
                "advanced": "This is a good move. {move} maintains positional harmony while creating subtle improvements in piece coordination."
            },
            "average": {
                "beginner": "This is a reasonable move. {move} keeps the game balanced.",
                "intermediate": "This is a reasonable move. {move} maintains the balance of the position.",
                "advanced": "This is a reasonable move. {move} maintains dynamic equilibrium without significantly altering the position's character."
            },
            "inaccuracy": {
                "beginner": "This move is slightly inaccurate. {move} gives up a small advantage.",
                "intermediate": "This move is slightly inaccurate. {move} allows the opponent to gain a small edge in the position.",
                "advanced": "This move is slightly inaccurate. {move} concedes a small but meaningful advantage, allowing the opponent to improve their coordination."
            },
            "mistake": {
                "beginner": "This is a mistake. {move} makes your position worse.",
                "intermediate": "This is a mistake. {move} significantly worsens the position and gives the opponent a clear advantage.",
                "advanced": "This is a mistake. {move} creates significant positional or tactical weaknesses that the opponent can exploit."
            },
            "blunder": {
                "beginner": "This is a blunder. {move} loses material or gives a big advantage to your opponent.",
                "intermediate": "This is a blunder. {move} loses material or gives a decisive advantage to the opponent.",
                "advanced": "This is a blunder. {move} results in material loss or a decisive positional disadvantage that fundamentally alters the game's outcome."
            }
        }
        
        quality_templates = base_templates.get(move_quality, base_templates["average"])
        return quality_templates.get(skill_level, quality_templates["intermediate"])
    
    def _extract_variables(
        self,
        move: str,
        patterns: List[Dict[str, Any]],
        evaluation_delta: float,
        move_quality: str,
        best_move: Optional[str],
    ) -> Dict[str, Any]:
        """
        Extract all variables from patterns and context for template substitution.
        
        Args:
            move: Move in SAN notation
            patterns: List of detected patterns
            evaluation_delta: Change in evaluation
            move_quality: Move quality classification
            best_move: Best move according to engine
            
        Returns:
            Dictionary of variables for template substitution
        """
        variables: Dict[str, Any] = {
            "move": move,
            "move_quality": move_quality,
            "evaluation_delta": f"{abs(evaluation_delta):.1f}",
            "evaluation_delta_raw": evaluation_delta,
        }
        
        if best_move:
            variables["best_move"] = best_move
        
        # Extract pattern-specific variables
        if patterns:
            primary_pattern = patterns[0]
            pattern_type = primary_pattern.get("type", "")
            category = primary_pattern.get("category", "")
            
            variables["pattern_type"] = pattern_type
            variables["pattern_category"] = category
            
            # Extract variables based on pattern type
            if pattern_type == "fork":
                variables.update(self._extract_fork_variables(primary_pattern))
            elif pattern_type == "pin":
                variables.update(self._extract_pin_variables(primary_pattern))
            elif pattern_type == "skewer":
                variables.update(self._extract_skewer_variables(primary_pattern))
            elif pattern_type == "discovered_attack":
                variables.update(self._extract_discovered_attack_variables(primary_pattern))
            elif pattern_type == "double_attack":
                variables.update(self._extract_double_attack_variables(primary_pattern))
            elif pattern_type == "weak_square":
                variables.update(self._extract_weak_square_variables(primary_pattern))
            elif pattern_type == "piece_activity":
                variables.update(self._extract_piece_activity_variables(primary_pattern))
            elif pattern_type == "king_safety":
                variables.update(self._extract_king_safety_variables(primary_pattern))
            elif pattern_type == "pawn_structure":
                variables.update(self._extract_pawn_structure_variables(primary_pattern))
            elif pattern_type == "king_activity":
                variables.update(self._extract_king_activity_variables(primary_pattern))
        
        return variables
    
    def _extract_fork_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from fork pattern."""
        variables = {}
        
        if "targets" in pattern:
            targets = pattern["targets"]
            target_squares = [t.get("square", "") for t in targets]
            target_pieces = [self._get_piece_name(t.get("piece", "")) for t in targets]
            
            variables["targets"] = ", ".join(target_squares)
            variables["target_pieces"] = ", ".join(target_pieces)
            variables["target_count"] = len(targets)
            
            if len(targets) >= 2:
                variables["first_target"] = target_squares[0]
                variables["second_target"] = target_squares[1]
                variables["first_target_piece"] = target_pieces[0]
                variables["second_target_piece"] = target_pieces[1]
        
        if "attacking_square" in pattern:
            variables["attacking_square"] = pattern["attacking_square"]
        
        if "attacking_piece" in pattern:
            variables["attacking_piece"] = self._get_piece_name(pattern["attacking_piece"])
        
        return variables
    
    def _extract_pin_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from pin pattern."""
        variables = {}
        
        if "pinned_square" in pattern:
            variables["pinned_square"] = pattern["pinned_square"]
        
        if "pinned_piece" in pattern:
            variables["pinned_piece"] = self._get_piece_name(pattern["pinned_piece"])
        
        if "valuable_square" in pattern:
            variables["valuable_square"] = pattern["valuable_square"]
        
        if "valuable_piece" in pattern:
            variables["valuable_piece"] = self._get_piece_name(pattern["valuable_piece"])
        
        if "attacking_square" in pattern:
            variables["attacking_square"] = pattern["attacking_square"]
        
        return variables
    
    def _extract_skewer_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from skewer pattern."""
        variables = {}
        
        if "valuable_square" in pattern:
            variables["valuable_square"] = pattern["valuable_square"]
        
        if "valuable_piece" in pattern:
            variables["valuable_piece"] = self._get_piece_name(pattern["valuable_piece"])
        
        if "exposed_square" in pattern:
            variables["exposed_square"] = pattern["exposed_square"]
        
        if "exposed_piece" in pattern:
            variables["exposed_piece"] = self._get_piece_name(pattern["exposed_piece"])
        
        if "attacking_square" in pattern:
            variables["attacking_square"] = pattern["attacking_square"]
        
        return variables
    
    def _extract_discovered_attack_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from discovered attack pattern."""
        variables = {}
        
        if "moved_piece" in pattern:
            variables["moved_piece"] = self._get_piece_name(pattern["moved_piece"])
        
        if "moved_from" in pattern:
            variables["moved_from"] = pattern["moved_from"]
        
        if "moved_to" in pattern:
            variables["moved_to"] = pattern["moved_to"]
        
        if "discovering_piece" in pattern:
            variables["discovering_piece"] = self._get_piece_name(pattern["discovering_piece"])
        
        if "discovering_square" in pattern:
            variables["discovering_square"] = pattern["discovering_square"]
        
        if "target_square" in pattern:
            variables["target_square"] = pattern["target_square"]
        
        if "target_piece" in pattern:
            variables["target_piece"] = self._get_piece_name(pattern["target_piece"])
        
        return variables
    
    def _extract_double_attack_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from double attack pattern."""
        variables = {}
        
        if "targets" in pattern:
            targets = pattern["targets"]
            target_squares = [t.get("square", "") for t in targets if t.get("piece")]
            target_pieces = [self._get_piece_name(t.get("piece", "")) for t in targets if t.get("piece")]
            
            variables["targets"] = ", ".join(target_squares)
            variables["target_pieces"] = ", ".join(target_pieces)
            variables["target_count"] = len(targets)
        
        if "attacking_square" in pattern:
            variables["attacking_square"] = pattern["attacking_square"]
        
        if "attacking_piece" in pattern:
            variables["attacking_piece"] = self._get_piece_name(pattern["attacking_piece"])
        
        return variables
    
    def _extract_weak_square_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from weak square pattern."""
        variables = {}
        
        if "square" in pattern:
            variables["weak_square"] = pattern["square"]
        
        if "side" in pattern:
            variables["side"] = pattern["side"]
        
        if "enemy_attackers" in pattern:
            variables["enemy_attackers"] = pattern["enemy_attackers"]
        
        if "friendly_defenders" in pattern:
            variables["friendly_defenders"] = pattern["friendly_defenders"]
        
        return variables
    
    def _extract_piece_activity_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from piece activity pattern."""
        variables = {}
        
        if "white_activity" in pattern:
            white = pattern["white_activity"]
            if white:
                variables["white_mobility"] = white.get("total_mobility", 0)
                variables["white_active_pieces"] = white.get("active_pieces_count", 0)
        
        if "black_activity" in pattern:
            black = pattern["black_activity"]
            if black:
                variables["black_mobility"] = black.get("total_mobility", 0)
                variables["black_active_pieces"] = black.get("active_pieces_count", 0)
        
        return variables
    
    def _extract_king_safety_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from king safety pattern."""
        variables = {}
        
        if "safety_issues" in pattern:
            issues = pattern["safety_issues"]
            if issues:
                first_issue = issues[0]
                variables["side"] = first_issue.get("side", "")
                variables["safety_score"] = first_issue.get("safety_score", 0)
                variables["attackers"] = first_issue.get("attackers", 0)
                variables["pawn_cover"] = first_issue.get("pawn_cover", 0)
                variables["king_square"] = first_issue.get("king_square", "")
                
                if "issues" in first_issue:
                    variables["safety_issues"] = "; ".join(first_issue["issues"])
        
        return variables
    
    def _extract_pawn_structure_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from pawn structure pattern."""
        variables = {}
        
        if "white_structure" in pattern:
            white = pattern["white_structure"]
            if white:
                variables["white_isolated_pawns"] = ", ".join(white.get("isolated_pawns", []))
                variables["white_doubled_pawns"] = ", ".join(white.get("doubled_pawns", []))
                variables["white_passed_pawns"] = ", ".join(white.get("passed_pawns", []))
        
        if "black_structure" in pattern:
            black = pattern["black_structure"]
            if black:
                variables["black_isolated_pawns"] = ", ".join(black.get("isolated_pawns", []))
                variables["black_doubled_pawns"] = ", ".join(black.get("doubled_pawns", []))
                variables["black_passed_pawns"] = ", ".join(black.get("passed_pawns", []))
        
        return variables
    
    def _extract_king_activity_variables(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Extract variables from king activity pattern."""
        variables = {}
        
        if "white_king_activity" in pattern:
            white = pattern["white_king_activity"]
            if white:
                variables["white_king_square"] = white.get("king_square", "")
                variables["white_king_mobility"] = white.get("mobility", 0)
                variables["white_king_advanced"] = white.get("is_advanced", False)
        
        if "black_king_activity" in pattern:
            black = pattern["black_king_activity"]
            if black:
                variables["black_king_square"] = black.get("king_square", "")
                variables["black_king_mobility"] = black.get("mobility", 0)
                variables["black_king_advanced"] = black.get("is_advanced", False)
        
        return variables
    
    def _fill_template(self, template: str, variables: Dict[str, Any]) -> str:
        """
        Fill template with variables using safe substitution.
        
        Args:
            template: Template string with {variable} placeholders
            variables: Dictionary of variable values
            
        Returns:
            Filled template string
        """
        explanation = template
        
        # Replace all variables in template
        # Use regex to find all {variable} patterns
        pattern = re.compile(r'\{(\w+)\}')
        
        def replace_var(match):
            var_name = match.group(1)
            if var_name in variables:
                value = variables[var_name]
                # Convert to string, handle lists and booleans
                if isinstance(value, list):
                    return ", ".join(str(v) for v in value)
                elif isinstance(value, bool):
                    return "yes" if value else "no"
                else:
                    return str(value)
            else:
                # Variable not found, leave placeholder or use empty string
                logger.debug(f"Template variable {var_name} not found in variables")
                return match.group(0)  # Keep original placeholder
        
        explanation = pattern.sub(replace_var, explanation)
        
        return explanation
    
    def _get_piece_name(self, piece_symbol: str) -> str:
        """
        Convert piece symbol to readable name.
        
        Args:
            piece_symbol: Piece symbol (K, Q, R, B, N, P or lowercase)
            
        Returns:
            Readable piece name
        """
        return self.PIECE_NAMES.get(piece_symbol, piece_symbol)
    
    def clear_cache(self):
        """Clear the template cache."""
        self._template_cache.clear()
