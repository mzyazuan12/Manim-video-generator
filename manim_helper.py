#!/usr/bin/env python3
"""
Manim Helper for TutorGPT

Centralized Manim code processing, validation, error fixing,
and rendering with comprehensive error handling.
"""

import os
import re
import subprocess
import tempfile
import shutil
import logging
from typing import Dict, Any, Optional, List, Tuple, Union
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from config import get_config
from cache_manager import get_cache_manager, CacheType, generate_content_hash

logger = logging.getLogger(__name__)

class ManimError(Exception):
    """Base exception for Manim-related errors"""
    pass

class ManimSyntaxError(ManimError):
    """Manim syntax error"""
    pass

class ManimLatexError(ManimError):
    """Manim LaTeX compilation error"""
    pass

class ManimRenderError(ManimError):
    """Manim rendering error"""
    pass

class ErrorType(Enum):
    """Types of Manim errors"""
    SYNTAX = "syntax"
    LATEX = "latex"
    IMPORT = "import"
    SCENE = "scene"
    ANIMATION = "animation"
    UNKNOWN = "unknown"

@dataclass
class ManimFixResult:
    """Result of Manim code fixing attempt"""
    fixed_code: str
    success: bool
    error_type: ErrorType
    original_error: str
    fix_description: str
    attempt_number: int

@dataclass
class RenderResult:
    """Result of Manim rendering"""
    success: bool
    video_path: Optional[str] = None
    error_message: Optional[str] = None
    render_time: float = 0.0
    scene_name: Optional[str] = None
    output_dir: Optional[str] = None
    logs: List[str] = None
    
    def __post_init__(self):
        if self.logs is None:
            self.logs = []

class ManimCodeValidator:
    """Validates Manim code for common issues"""
    
    def __init__(self):
        self.config = get_config()
        
        # Common problematic patterns
        self.problematic_patterns = [
            (r'\\frac\{[^}]*\}\{[^}]*\}', 'LaTeX frac command'),
            (r'\\sqrt\{[^}]*\}', 'LaTeX sqrt command'),
            (r'\\sum_\{[^}]*\}', 'LaTeX sum command'),
            (r'\\int_\{[^}]*\}', 'LaTeX integral command'),
            (r'\\lim_\{[^}]*\}', 'LaTeX limit command'),
            (r'\\[a-zA-Z]+\{[^}]*\}', 'Complex LaTeX commands')
        ]
        
        # Required imports
        self.required_imports = [
            'from manim import *'
        ]
    
    def validate_code(self, code: str) -> Tuple[bool, List[str]]:
        """Validate Manim code and return issues"""
        issues = []
        
        # Check for required imports
        for required_import in self.required_imports:
            if required_import not in code:
                issues.append(f"Missing required import: {required_import}")
        
        # Check for Scene class
        if not re.search(r'class\s+\w+\s*\(\s*Scene\s*\)', code):
            issues.append("No Scene class found")
        
        # Check for construct method
        if 'def construct(self):' not in code:
            issues.append("No construct method found")
        
        # Check for problematic LaTeX patterns
        for pattern, description in self.problematic_patterns:
            if re.search(pattern, code):
                issues.append(f"Potentially problematic LaTeX: {description}")
        
        # Check for common syntax issues
        if code.count('(') != code.count(')'):
            issues.append("Mismatched parentheses")
        
        if code.count('{') != code.count('}'):
            issues.append("Mismatched braces")
        
        # Check for proper indentation (basic check)
        lines = code.split('\n')
        in_class = False
        in_method = False
        
        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            
            if stripped.startswith('class '):
                in_class = True
                in_method = False
            elif stripped.startswith('def ') and in_class:
                in_method = True
            elif in_method and not line.startswith('    ') and not line.startswith('\t'):
                if stripped and not stripped.startswith('class ') and not stripped.startswith('def '):
                    issues.append(f"Indentation issue at line {line_num}")
        
        return len(issues) == 0, issues
    
    def extract_scene_name(self, code: str) -> Optional[str]:
        """Extract scene class name from Manim code"""
        # Look for class definition that inherits from Scene
        pattern = r'class\s+(\w+)\s*\(\s*Scene\s*\)'
        match = re.search(pattern, code)
        
        if match:
            return match.group(1)
        
        # Fallback: look for any class definition
        pattern = r'class\s+(\w+)\s*\([^)]*\)'
        match = re.search(pattern, code)
        
        if match:
            return match.group(1)
        
        return None
    
    def suggest_fixes(self, code: str, error_message: str) -> List[str]:
        """Suggest fixes based on error message"""
        suggestions = []
        
        error_lower = error_message.lower()
        
        # LaTeX-specific fixes
        if 'latex' in error_lower or 'tex' in error_lower:
            suggestions.extend([
                "Simplify LaTeX expressions",
                "Remove complex mathematical notation",
                "Use MathTex instead of Tex for math expressions",
                "Escape special characters in LaTeX"
            ])
        
        # Import-related fixes
        if 'import' in error_lower or 'module' in error_lower:
            suggestions.extend([
                "Add missing imports",
                "Check Manim version compatibility",
                "Use 'from manim import *' for simplicity"
            ])
        
        # Syntax fixes
        if 'syntax' in error_lower or 'invalid' in error_lower:
            suggestions.extend([
                "Check parentheses and brackets matching",
                "Verify proper indentation",
                "Check for missing colons after class/method definitions"
            ])
        
        # Animation-specific fixes
        if 'animation' in error_lower or 'mobject' in error_lower:
            suggestions.extend([
                "Ensure all objects are properly created before animation",
                "Check animation method names and parameters",
                "Verify object types are compatible with animations"
            ])
        
        return suggestions

class ManimCodeFixer:
    """Fixes common Manim code issues"""
    
    def __init__(self):
        self.config = get_config()
        self.validator = ManimCodeValidator()
        
        # Pre-compiled regex patterns for performance
        self.fix_patterns = {
            # LaTeX fixes
            'frac_fix': re.compile(r'\\frac\{([^}]*)\}\{([^}]*)\}'),
            'sqrt_fix': re.compile(r'\\sqrt\{([^}]*)\}'),
            'complex_latex': re.compile(r'\\[a-zA-Z]+\{[^}]*\}'),
            
            # Syntax fixes
            'double_quotes': re.compile(r'"([^"]*(?:\\.[^"]*)*?)"'),
            'trailing_comma': re.compile(r',\s*([}\]])'),
            
            # Import fixes
            'manim_import': re.compile(r'^(from manim import \*)', re.MULTILINE),
        }
    
    def fix_latex_errors(self, code: str) -> str:
        """Fix common LaTeX errors in Manim code"""
        fixed_code = code
        
        # Replace complex fractions with simpler text
        fixed_code = self.fix_patterns['frac_fix'].sub(
            lambda m: f"({m.group(1)}) / ({m.group(2)})",
            fixed_code
        )
        
        # Replace square roots with simpler notation
        fixed_code = self.fix_patterns['sqrt_fix'].sub(
            lambda m: f"sqrt({m.group(1)})",
            fixed_code
        )
        
        # Remove or simplify other complex LaTeX commands
        def simplify_latex(match):
            command = match.group(0)
            # Keep simple commands, remove complex ones
            if any(simple in command for simple in ['\\text', '\\mathbf', '\\mathrm']):
                return command
            else:
                # Extract content from braces
                content = re.search(r'\{([^}]*)\}', command)
                return content.group(1) if content else ''
        
        fixed_code = self.fix_patterns['complex_latex'].sub(simplify_latex, fixed_code)
        
        return fixed_code
    
    def fix_syntax_errors(self, code: str) -> str:
        """Fix common syntax errors"""
        fixed_code = code
        
        # Fix trailing commas
        fixed_code = self.fix_patterns['trailing_comma'].sub(r'\1', fixed_code)
        
        # Ensure proper imports
        if 'from manim import *' not in fixed_code:
            fixed_code = 'from manim import *\n\n' + fixed_code
        
        # Fix common indentation issues (basic)
        lines = fixed_code.split('\n')
        fixed_lines = []
        in_class = False
        in_method = False
        
        for line in lines:
            stripped = line.strip()
            
            if stripped.startswith('class '):
                fixed_lines.append(line)
                in_class = True
                in_method = False
            elif stripped.startswith('def ') and in_class:
                # Ensure method is indented
                if not line.startswith('    '):
                    line = '    ' + stripped
                fixed_lines.append(line)
                in_method = True
            elif in_method and stripped and not line.startswith('    ') and not line.startswith('\t'):
                # Ensure method content is indented
                if not stripped.startswith(('class ', 'def ', 'from ', 'import ')):
                    line = '        ' + stripped
                fixed_lines.append(line)
            else:
                fixed_lines.append(line)
        
        return '\n'.join(fixed_lines)
    
    def fix_scene_issues(self, code: str) -> str:
        """Fix Scene class issues"""
        fixed_code = code
        
        # Ensure there's a Scene class
        if not re.search(r'class\s+\w+\s*\(\s*Scene\s*\)', fixed_code):
            # Try to find any class and make it inherit from Scene
            class_match = re.search(r'class\s+(\w+)\s*\([^)]*\)', fixed_code)
            if class_match:
                old_class = class_match.group(0)
                new_class = f"class {class_match.group(1)}(Scene)"
                fixed_code = fixed_code.replace(old_class, new_class)
            else:
                # Add a basic Scene class
                scene_template = '''
class ManimScene(Scene):
    def construct(self):
        # Original code content
        pass
'''
                fixed_code = fixed_code + scene_template
        
        # Ensure construct method exists
        if 'def construct(self):' not in fixed_code:
            # Find the Scene class and add construct method
            scene_pattern = r'(class\s+\w+\s*\(\s*Scene\s*\)\s*:)'
            match = re.search(scene_pattern, fixed_code)
            if match:
                class_def = match.group(1)
                construct_method = '\n    def construct(self):\n        pass'
                fixed_code = fixed_code.replace(class_def, class_def + construct_method)
        
        return fixed_code
    
    def apply_pattern_fixes(self, code: str, error_message: str) -> str:
        """Apply pattern-based fixes based on error message"""
        fixed_code = code
        error_lower = error_message.lower()
        
        # LaTeX error patterns
        if any(latex_error in error_lower for latex_error in ['latex', 'tex', 'frac83', 'undefined control sequence']):
            fixed_code = self.fix_latex_errors(fixed_code)
        
        # Syntax error patterns
        if any(syntax_error in error_lower for syntax_error in ['syntax', 'invalid', 'unexpected']):
            fixed_code = self.fix_syntax_errors(fixed_code)
        
        # Import error patterns
        if any(import_error in error_lower for import_error in ['import', 'module', 'name']):
            if 'from manim import *' not in fixed_code:
                fixed_code = 'from manim import *\n\n' + fixed_code
                
            # Fix specific color-related name errors
            if "name 'light_blue' is not defined" in error_lower or "name 'LIGHT_BLUE' is not defined" in error_lower:
                logger.info("Fixing LIGHT_BLUE color definition error")
                # Add color constants import if not present
                if 'from manim.utils.color import' not in fixed_code:
                    fixed_code = 'from manim.utils.color import *\n' + fixed_code
                # As a fallback, also define the color directly
                if 'LIGHT_BLUE' not in fixed_code.split('='):
                    fixed_code = 'LIGHT_BLUE = "#ADD8E6"  # Light blue color definition\n' + fixed_code
            
            # Handle other common color-related name errors
            color_patterns = [
                (r"name '([A-Z_]+_BLUE)' is not defined", "BLUE"),
                (r"name '([A-Z_]+_RED)' is not defined", "RED"),
                (r"name '([A-Z_]+_GREEN)' is not defined", "GREEN"),
                (r"name '([A-Z_]+_YELLOW)' is not defined", "YELLOW"),
                (r"name '([A-Z_]+_PURPLE)' is not defined", "PURPLE"),
                (r"name '([A-Z_]+_TEAL)' is not defined", "TEAL"),
                (r"name '([A-Z_]+_ORANGE)' is not defined", "ORANGE"),
                (r"name '([A-Z_]+_PINK)' is not defined", "PINK"),
            ]
            
            for pattern, replacement in color_patterns:
                if re.search(pattern, error_message, re.IGNORECASE):
                    color_name = re.search(pattern, error_message, re.IGNORECASE).group(1)
                    logger.info(f"Replacing undefined color {color_name} with {replacement}")
                    fixed_code = re.sub(r'\b' + color_name + r'\b', replacement, fixed_code)
        
        # Scene error patterns
        if any(scene_error in error_lower for scene_error in ['scene', 'construct', 'class']):
            fixed_code = self.fix_scene_issues(fixed_code)
        
        return fixed_code
    
    def fix_code(self, code: str, error_message: str = "", attempt: int = 1) -> ManimFixResult:
        """Attempt to fix Manim code"""
        original_code = code
        error_type = self._classify_error(error_message)
        
        try:
            # Apply appropriate fixes based on error type
            if error_type == ErrorType.LATEX:
                fixed_code = self.fix_latex_errors(code)
                fix_description = "Applied LaTeX error fixes"
            elif error_type == ErrorType.SYNTAX:
                fixed_code = self.fix_syntax_errors(code)
                fix_description = "Applied syntax error fixes"
            elif error_type == ErrorType.IMPORT:
                fixed_code = code
                if 'from manim import *' not in fixed_code:
                    fixed_code = 'from manim import *\n\n' + fixed_code
                fix_description = "Added missing imports"
            elif error_type == ErrorType.SCENE:
                fixed_code = self.fix_scene_issues(code)
                fix_description = "Fixed Scene class issues"
            else:
                # Apply pattern-based fixes
                fixed_code = self.apply_pattern_fixes(code, error_message)
                fix_description = "Applied pattern-based fixes"
            
            # Validate the fixed code
            is_valid, issues = self.validator.validate_code(fixed_code)
            
            return ManimFixResult(
                fixed_code=fixed_code,
                success=is_valid,
                error_type=error_type,
                original_error=error_message,
                fix_description=fix_description,
                attempt_number=attempt
            )
            
        except Exception as e:
            logger.error(f"Error during code fixing: {str(e)}")
            return ManimFixResult(
                fixed_code=original_code,
                success=False,
                error_type=ErrorType.UNKNOWN,
                original_error=error_message,
                fix_description=f"Fix attempt failed: {str(e)}",
                attempt_number=attempt
            )
    
    def _classify_error(self, error_message: str) -> ErrorType:
        """Classify error type based on error message"""
        error_lower = error_message.lower()
        
        if any(latex_keyword in error_lower for latex_keyword in ['latex', 'tex', 'frac83', 'undefined control sequence']):
            return ErrorType.LATEX
        elif any(syntax_keyword in error_lower for syntax_keyword in ['syntax', 'invalid', 'unexpected']):
            return ErrorType.SYNTAX
        elif any(import_keyword in error_lower for import_keyword in ['import', 'module', 'name', 'is not defined']):
            # Check if it's a color-related name error
            if any(color_keyword in error_lower for color_keyword in ['color', 'blue', 'red', 'green', 'yellow', 'purple', 'teal', 'orange', 'pink']):
                logger.info(f"Classified as import error (color-related): {error_message}")
            return ErrorType.IMPORT
        elif any(scene_keyword in error_lower for scene_keyword in ['scene', 'construct', 'class']):
            return ErrorType.SCENE
        else:
            return ErrorType.UNKNOWN

class ManimRenderer:
    """Handles Manim video rendering"""
    
    def __init__(self):
        self.config = get_config()
        self.cache_manager = get_cache_manager()
        self.validator = ManimCodeValidator()
        self.fixer = ManimCodeFixer()
    
    def render_video(self, manim_code: str, scene_name: Optional[str] = None, 
                    output_dir: Optional[str] = None, use_cache: bool = True) -> RenderResult:
        """Render Manim video with error handling and caching"""
        import time
        start_time = time.time()
        
        # Generate cache key
        code_hash = generate_content_hash(manim_code)
        
        # Check cache first
        if use_cache:
            cached_video = self.cache_manager.get_video(code_hash)
            if cached_video and os.path.exists(cached_video):
                logger.info(f"Using cached video: {cached_video}")
                return RenderResult(
                    success=True,
                    video_path=cached_video,
                    render_time=time.time() - start_time,
                    scene_name=scene_name
                )
        
        # Extract scene name if not provided
        if scene_name is None:
            scene_name = self.validator.extract_scene_name(manim_code)
            if scene_name is None:
                return RenderResult(
                    success=False,
                    error_message="Could not extract scene name from Manim code",
                    render_time=time.time() - start_time
                )
        
        # Create temporary directory
        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="manim_render_")
        
        try:
            # Validate code before rendering
            is_valid, issues = self.validator.validate_code(manim_code)
            if not is_valid:
                logger.warning(f"Code validation issues: {issues}")
            
            # Write code to file
            code_file = os.path.join(output_dir, "scene.py")
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(manim_code)
            
            # Attempt rendering with error correction
            result = self._render_with_error_correction(
                code_file, scene_name, output_dir, manim_code
            )
            
            # Cache successful result
            if result.success and result.video_path and use_cache:
                self.cache_manager.cache_video(code_hash, result.video_path)
            
            result.render_time = time.time() - start_time
            return result
            
        except Exception as e:
            logger.error(f"Unexpected error during rendering: {str(e)}")
            return RenderResult(
                success=False,
                error_message=f"Unexpected rendering error: {str(e)}",
                render_time=time.time() - start_time,
                output_dir=output_dir
            )
    
    def _render_with_error_correction(self, code_file: str, scene_name: str, 
                                    output_dir: str, original_code: str) -> RenderResult:
        """Render with automatic error correction"""
        max_attempts = self.config.manim.max_fix_attempts
        current_code = original_code
        
        for attempt in range(max_attempts):
            logger.info(f"Rendering attempt {attempt + 1}/{max_attempts}")
            
            # Try rendering
            result = self._execute_manim_command(code_file, scene_name, output_dir)
            
            if result.success:
                logger.info(f"Rendering successful on attempt {attempt + 1}")
                return result
            
            # If not the last attempt, try to fix the code
            if attempt < max_attempts - 1:
                logger.info(f"Attempting to fix code after error: {result.error_message}")
                
                fix_result = self.fixer.fix_code(current_code, result.error_message, attempt + 1)
                
                if fix_result.success:
                    current_code = fix_result.fixed_code
                    
                    # Write fixed code to file
                    with open(code_file, 'w', encoding='utf-8') as f:
                        f.write(current_code)
                    
                    logger.info(f"Applied fix: {fix_result.fix_description}")
                else:
                    logger.warning(f"Code fix failed: {fix_result.fix_description}")
                    break
            else:
                logger.error(f"All rendering attempts failed")
        
        # All attempts failed
        return RenderResult(
            success=False,
            error_message=f"Rendering failed after {max_attempts} attempts. Last error: {result.error_message}",
            output_dir=output_dir,
            logs=result.logs
        )
    
    def _execute_manim_command(self, code_file: str, scene_name: str, output_dir: str) -> RenderResult:
        """Execute Manim command and capture output"""
        # Build Manim command
        cmd = ['manim'] + self.config.get_manim_command_args() + [
            code_file, scene_name, '-o', output_dir
        ]
        
        logger.info(f"Executing: {' '.join(cmd)}")
        
        try:
            # Execute command
            process = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config.performance.manim_timeout,
                cwd=output_dir
            )
            
            # Capture logs
            logs = []
            if process.stdout:
                logs.extend(process.stdout.split('\n'))
            if process.stderr:
                logs.extend(process.stderr.split('\n'))
            
            if process.returncode == 0:
                # Find generated video file
                video_path = self._find_generated_video(output_dir, scene_name)
                
                if video_path:
                    return RenderResult(
                        success=True,
                        video_path=video_path,
                        scene_name=scene_name,
                        output_dir=output_dir,
                        logs=logs
                    )
                else:
                    return RenderResult(
                        success=False,
                        error_message="Video file not found after successful rendering",
                        output_dir=output_dir,
                        logs=logs
                    )
            else:
                # Extract meaningful error message
                error_message = self._extract_error_message(process.stderr, process.stdout)
                
                return RenderResult(
                    success=False,
                    error_message=error_message,
                    output_dir=output_dir,
                    logs=logs
                )
                
        except subprocess.TimeoutExpired:
            return RenderResult(
                success=False,
                error_message=f"Rendering timed out after {self.config.performance.manim_timeout} seconds",
                output_dir=output_dir
            )
        except Exception as e:
            return RenderResult(
                success=False,
                error_message=f"Command execution failed: {str(e)}",
                output_dir=output_dir
            )
    
    def _find_generated_video(self, output_dir: str, scene_name: str) -> Optional[str]:
        """Find the generated video file"""
        # Common video file patterns
        patterns = [
            f"{scene_name}.mp4",
            f"{scene_name}_*.mp4",
            "*.mp4"
        ]
        
        for pattern in patterns:
            import glob
            matches = glob.glob(os.path.join(output_dir, "**", pattern), recursive=True)
            if matches:
                # Return the most recent file
                return max(matches, key=os.path.getctime)
        
        return None
    
    def _extract_error_message(self, stderr: str, stdout: str) -> str:
        """Extract meaningful error message from command output"""
        # Combine stderr and stdout
        full_output = (stderr or "") + "\n" + (stdout or "")
        
        # Look for specific error patterns
        error_patterns = [
            r'Error: (.+)',
            r'Exception: (.+)',
            r'LaTeX Error: (.+)',
            r'SyntaxError: (.+)',
            r'ImportError: (.+)',
            r'NameError: (.+)',
            r'TypeError: (.+)',
            r'ValueError: (.+)'
        ]
        
        for pattern in error_patterns:
            match = re.search(pattern, full_output, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        # Fallback: return last non-empty line
        lines = [line.strip() for line in full_output.split('\n') if line.strip()]
        if lines:
            return lines[-1]
        
        return "Unknown rendering error"
    
    def cleanup_temp_files(self, output_dir: str):
        """Clean up temporary files"""
        try:
            if os.path.exists(output_dir) and output_dir.startswith('/tmp'):
                shutil.rmtree(output_dir)
                logger.info(f"Cleaned up temporary directory: {output_dir}")
        except Exception as e:
            logger.warning(f"Failed to cleanup {output_dir}: {str(e)}")

# Global Manim helper instance
_manim_helper_instance = None

def get_manim_renderer() -> ManimRenderer:
    """Get global Manim renderer instance (singleton pattern)"""
    global _manim_helper_instance
    if _manim_helper_instance is None:
        _manim_helper_instance = ManimRenderer()
    return _manim_helper_instance

def reload_manim_renderer() -> ManimRenderer:
    """Reload Manim renderer (useful for testing)"""
    global _manim_helper_instance
    _manim_helper_instance = None
    return get_manim_renderer()

# Utility functions
def validate_manim_code(code: str) -> Tuple[bool, List[str]]:
    """Validate Manim code (convenience function)"""
    validator = ManimCodeValidator()
    return validator.validate_code(code)

def extract_scene_name(code: str) -> Optional[str]:
    """Extract scene name from Manim code (convenience function)"""
    validator = ManimCodeValidator()
    return validator.extract_scene_name(code)

def fix_manim_code(code: str, error_message: str = "") -> ManimFixResult:
    """Fix Manim code (convenience function)"""
    fixer = ManimCodeFixer()
    return fixer.fix_code(code, error_message)

if __name__ == '__main__':
    # Example usage and testing
    import logging
    logging.basicConfig(level=logging.INFO)
    
    # Test code validation
    test_code = '''
from manim import *

class TestScene(Scene):
    def construct(self):
        text = Text("Hello, Manim!")
        self.play(Write(text))
        self.wait(2)
'''
    
    is_valid, issues = validate_manim_code(test_code)
    print(f"Code validation: {'✓' if is_valid else '✗'}")
    if issues:
        print(f"Issues: {issues}")
    
    # Test scene name extraction
    scene_name = extract_scene_name(test_code)
    print(f"Scene name: {scene_name}")
    
    # Test code fixing
    broken_code = '''
class BrokenScene(Scene):
    def construct(self):
        text = Text("Broken \\frac{1}{2} code")
        self.play(Write(text)
        self.wait(2)
'''
    
    fix_result = fix_manim_code(broken_code, "SyntaxError: invalid syntax")
    print(f"Code fix: {'✓' if fix_result.success else '✗'}")
    print(f"Fix description: {fix_result.fix_description}")
    
    # Test renderer (if Manim is available)
    try:
        renderer = get_manim_renderer()
        print("Manim renderer initialized successfully")
    except Exception as e:
        print(f"Manim renderer initialization failed: {e}")