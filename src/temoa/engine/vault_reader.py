"""
Vault content reader for the Synthesis Project.
"""
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging
from tqdm import tqdm
from nahuatl_frontmatter import parse_content
from .chunking import should_chunk, chunk_document, chunk_by_headings

logger = logging.getLogger(__name__)


class VaultContent:
    """Represents content from a single vault file or chunk."""

    def __init__(
        self,
        file_path: Path,
        title: str,
        content: str,
        vault_root: Path,
        frontmatter: Optional[Dict] = None,
        tags: Optional[List[str]] = None,
        is_chunk: bool = False,
        chunk_index: Optional[int] = None,
        chunk_total: Optional[int] = None,
        chunk_start: Optional[int] = None,
        chunk_end: Optional[int] = None
    ):
        self.file_path = file_path
        self.relative_path = str(file_path.relative_to(vault_root))
        self.title = title
        self.content = content
        self.frontmatter = frontmatter or {}
        self.tags = tags or []
        self.created_date = frontmatter.get('created') if frontmatter else None
        self.modified_date = file_path.stat().st_mtime

        # Chunk metadata
        self.is_chunk = is_chunk
        self.chunk_index = chunk_index
        self.chunk_total = chunk_total
        self.chunk_start = chunk_start
        self.chunk_end = chunk_end

    def __repr__(self):
        chunk_info = f" [chunk {self.chunk_index + 1}/{self.chunk_total}]" if self.is_chunk else ""
        return f"VaultContent('{self.relative_path}', {len(self.content)} chars{chunk_info})"


def glob_match(path: str, pattern: str) -> bool:
    """Match a vault-relative POSIX path against a glob anchored at the vault root.

    ``*`` and ``?`` stay within one path segment; ``**`` matches any number of
    segments, so ``log/**`` is everything under log/ and ``clauding/*.md`` only
    the files directly in clauding/.
    """
    parts, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            parts.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            parts.append(".*")
            i += 2
        elif pattern[i] == "*":
            parts.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            parts.append("[^/]")
            i += 1
        else:
            parts.append(re.escape(pattern[i]))
            i += 1
    return re.fullmatch("".join(parts), path) is not None


class VaultReader:
    """Reads and processes vault content for embedding generation."""
    
    def __init__(self, vault_root: Path):
        """Initialize with vault root directory."""
        self.vault_root = Path(vault_root)
        # "window" (fixed-size sliding window) or "headings"; the indexing
        # commands set it from index.chunk_strategy
        self.chunk_strategy = "window"
        # Vault-relative glob patterns skipped on top of the built-in ones;
        # the indexing commands set them from index.exclude
        self.extra_excludes: List[str] = []
        if not self.vault_root.exists():
            raise ValueError(f"Vault root does not exist: {vault_root}")
        
        logger.info(f"VaultReader initialized for: {self.vault_root}")
    
    def discover_files(self, include_patterns: List[str] = None, exclude_patterns: List[str] = None) -> List[Path]:
        """Discover all text files in the vault.

        Args:
            include_patterns: Glob patterns for files to include (default: markdown and text files)
            exclude_patterns: Glob patterns for files to exclude

        Returns:
            List of text file paths
        """
        if include_patterns is None:
            include_patterns = ["**/*.md", "**/*.txt"]
        
        if exclude_patterns is None:
            exclude_patterns = [
                ".obsidian/**",
                ".tools/**", 
                ".trash/**",
                ".claude/**",
                "Utilities/**",
                "**/.DS_Store",
                "**/.venv/**",
                "**/node_modules/**"
            ]
        
        all_files = []
        for pattern in include_patterns:
            all_files.extend(self.vault_root.glob(pattern))
        
        filtered_files = []
        for file_path in all_files:
            relative_path = file_path.relative_to(self.vault_root)
            relative_str = str(relative_path)
            
            exclude = False
            
            # Check for any dot directory at any level
            path_parts = relative_path.parts
            for part in path_parts:
                if part.startswith('.') and part != '..':
                    exclude = True
                    break
            
            # Check for Utilities directory
            if not exclude and 'Utilities' in path_parts:
                exclude = True
            
            # Check for other exclusions if not already excluded
            if not exclude:
                for exclude_pattern in exclude_patterns:
                    if '/.venv/' in relative_str or relative_str.startswith('.venv/'):
                        exclude = True
                        break
                    elif '/node_modules/' in relative_str or relative_str.startswith('node_modules/'):
                        exclude = True
                        break
                    elif relative_path.match(exclude_pattern):
                        exclude = True
                        break
            
            if not exclude and any(glob_match(relative_path.as_posix(), p) for p in self.extra_excludes):
                exclude = True

            if not exclude:
                filtered_files.append(file_path)
        
        logger.info(f"Discovered {len(filtered_files)} markdown files")
        return sorted(filtered_files)
    
    def parse_frontmatter(self, content: str, file_path: Optional[Path] = None) -> Tuple[Optional[Dict], str]:
        """Parse YAML frontmatter from markdown content.

        Now delegates to nahuatl-frontmatter shared library.

        Args:
            content: Markdown content with potential frontmatter
            file_path: Optional file path for better error reporting

        Returns:
            Tuple of (frontmatter_dict, content_without_frontmatter)
        """
        metadata, body = parse_content(content)

        if metadata is None and file_path:
            logger.debug(f"No frontmatter or parse error in {file_path}")

        return metadata, body
    
    def extract_inline_tags(self, content: str) -> List[str]:
        """Extract inline #tags from markdown content."""
        tag_pattern = r'#([a-zA-Z0-9_-]+)'
        matches = re.findall(tag_pattern, content)
        return list(set(matches))
    
    @staticmethod
    def clean_content(content: str) -> str:
        """Clean markdown content for embedding.

        Removes wiki links, cleans formatting, preserves readable text.
        """
        content = re.sub(r'\[\[([^\]]+)\]\]', r'\1', content)
        content = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', content)
        content = re.sub(r'#+\s*', '', content)
        content = re.sub(r'\*\*([^*]+)\*\*', r'\1', content)
        content = re.sub(r'\*([^*]+)\*', r'\1', content)
        content = re.sub(r'`([^`]+)`', r'\1', content)
        content = re.sub(r'\n+', ' ', content)
        content = content.strip()
        return content

    @staticmethod
    def compose_embedding_content(
        description: Optional[str],
        cleaned_content: str,
        title: Optional[str] = None,
    ) -> str:
        """Compose the text embedded and chunked for a note: description + cleaned body.

        A note with no body (a hub such as a person or film stub) is embedded as
        "title. description": its description alone may not name it ("Aw c'mon,
        you know who George Orwell is"). A note with neither stays empty and is
        skipped by read_vault.
        """
        if description and not cleaned_content and title:
            return f"{title}. {description}"
        if description:
            return f"{description}. {cleaned_content}"
        return cleaned_content

    def read_file(self, file_path: Path) -> Optional[VaultContent]:
        """Read a single vault file and extract content.

        Returns:
            VaultContent object or None if file cannot be read
        """
        try:
            # Check if file exists first
            if not file_path.exists():
                logger.debug(f"Skipping missing file: {file_path}")
                return None

            with open(file_path, 'r', encoding='utf-8') as f:
                raw_content = f.read()

            frontmatter, content = self.parse_frontmatter(raw_content, file_path)

            title = file_path.stem
            if frontmatter and 'title' in frontmatter:
                title = frontmatter['title']

            tags = []
            if frontmatter and 'tags' in frontmatter:
                if isinstance(frontmatter['tags'], list):
                    tags.extend(frontmatter['tags'])
                elif isinstance(frontmatter['tags'], str):
                    tags.append(frontmatter['tags'])

            # Only use frontmatter tags, skip inline tags
            tags = list(set(tags))

            cleaned_content = self.clean_content(content)
            description = frontmatter.get('description') if frontmatter else None
            embedding_content = self.compose_embedding_content(description, cleaned_content, str(title))

            return VaultContent(
                file_path=file_path,
                title=title,
                content=embedding_content,
                vault_root=self.vault_root,
                frontmatter=frontmatter,
                tags=tags
            )

        except FileNotFoundError:
            # File was deleted between exists() check and open() - race condition
            logger.debug(f"File disappeared during read: {file_path}")
            return None
        except Exception as e:
            logger.error(f"Failed to read file {file_path}: {e}")
            return None

    def read_file_chunked(
        self,
        file_path: Path,
        chunk_size: int = 2000,
        chunk_overlap: int = 400,
        chunk_threshold: int = 4000
    ) -> List[VaultContent]:
        """Read a single vault file and return chunks if needed.

        Args:
            file_path: Path to the file
            chunk_size: Target size for each chunk in characters
            chunk_overlap: Number of overlapping characters between chunks
            chunk_threshold: Minimum file size before chunking is applied

        Returns:
            List of VaultContent objects (one per chunk, or single item if no chunking needed)
        """
        try:
            # Check if file exists first
            if not file_path.exists():
                logger.debug(f"Skipping missing file: {file_path}")
                return []

            with open(file_path, 'r', encoding='utf-8') as f:
                raw_content = f.read()

            frontmatter, content = self.parse_frontmatter(raw_content, file_path)

            title = file_path.stem
            if frontmatter and 'title' in frontmatter:
                title = frontmatter['title']

            tags = []
            if frontmatter and 'tags' in frontmatter:
                if isinstance(frontmatter['tags'], list):
                    tags.extend(frontmatter['tags'])
                elif isinstance(frontmatter['tags'], str):
                    tags.append(frontmatter['tags'])

            tags = list(set(tags))
            cleaned_content = self.clean_content(content)
            description = frontmatter.get('description') if frontmatter else None
            embedding_content = self.compose_embedding_content(description, cleaned_content, str(title))

            # Check if chunking is needed
            if not should_chunk(embedding_content, threshold=chunk_threshold):
                # Return single VaultContent (not chunked)
                return [VaultContent(
                    file_path=file_path,
                    title=title,
                    content=embedding_content,
                    vault_root=self.vault_root,
                    frontmatter=frontmatter,
                    tags=tags
                )]

            # Chunk the content
            if self.chunk_strategy == "headings":
                chunks = chunk_by_headings(
                    content, self.clean_content, str(title), description,
                    file_path=str(file_path), chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap, metadata=frontmatter,
                )
            else:
                chunks = chunk_document(
                    content=embedding_content,
                    file_path=str(file_path),
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    metadata=frontmatter
                )

            # Convert chunks to VaultContent objects
            vault_contents = []
            for chunk in chunks:
                vault_contents.append(VaultContent(
                    file_path=file_path,
                    title=title,
                    content=chunk.content,
                    vault_root=self.vault_root,
                    frontmatter=frontmatter,
                    tags=tags,
                    is_chunk=True,
                    chunk_index=chunk.chunk_index,
                    chunk_total=chunk.chunk_total,
                    chunk_start=chunk.start_offset,
                    chunk_end=chunk.end_offset
                ))

            logger.debug(f"Chunked {file_path.name}: {len(embedding_content)} chars -> {len(chunks)} chunks")
            return vault_contents

        except FileNotFoundError:
            # File was deleted between exists() check and open() - race condition
            logger.debug(f"File disappeared during read: {file_path}")
            return []
        except Exception as e:
            logger.error(f"Failed to read/chunk file {file_path}: {e}")
            return []

    def read_vault(self, limit: Optional[int] = None, enable_chunking: bool = False,
                   chunk_size: int = 2000, chunk_overlap: int = 400,
                   chunk_threshold: int = 4000, show_progress: bool = True) -> List[VaultContent]:
        """Read all vault content.

        Args:
            limit: Optional limit on number of files to process (for testing)
            enable_chunking: If True, split large files into chunks
            chunk_size: Target size for each chunk in characters (default: 2000)
            chunk_overlap: Number of overlapping characters between chunks (default: 400)
            chunk_threshold: Minimum file size before chunking is applied (default: 4000)

        Returns:
            List of VaultContent objects (may include multiple chunks per file if chunking enabled)
        """
        files = self.discover_files()

        if limit:
            files = files[:limit]

        content_objects = []

        if enable_chunking:
            for file_path in tqdm(files, desc="Reading vault files (with chunking)", disable=not show_progress):
                chunks = self.read_file_chunked(
                    file_path,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                    chunk_threshold=chunk_threshold
                )
                # A note with no body and no description embeds as an empty
                # string, which some models rank near every query
                content_objects.extend(c for c in chunks if c.content.strip())

            num_files = len(files)
            num_chunks = len(content_objects)
            num_chunked = sum(1 for c in content_objects if c.is_chunk)
            logger.info(f"Successfully read {num_files} files -> {num_chunks} content items ({num_chunked} chunks)")
        else:
            for file_path in tqdm(files, desc="Reading vault files", disable=not show_progress):
                content = self.read_file(file_path)
                if content and content.content.strip():
                    content_objects.append(content)

            logger.info(f"Successfully read {len(content_objects)} files")

        return content_objects
    
    def get_strategic_subset(self, target_count: int = 200) -> List[Path]:
        """Get a strategic subset of files for embeddings.
        
        Selects files across key domains for semantic diversity:
        - Daily notes (recent entries for temporal patterns)
        - Reference/Tech (technical interests)
        - Reference/Culture (films, books, creative content) 
        - L/ directory (personal reflections)
        - Other reference materials
        
        Args:
            target_count: Target number of files to select
            
        Returns:
            List of strategically selected file paths
        """
        all_files = self.discover_files()
        
        daily_files = [f for f in all_files if "/Daily/" in str(f)]
        reference_tech = [f for f in all_files if "/Reference/Tech/" in str(f)]
        reference_culture = [f for f in all_files if "/Reference/Culture/" in str(f)]
        l_files = [f for f in all_files if "/L/" in str(f) and "/Daily/" not in str(f)]
        other_reference = [f for f in all_files if "/Reference/" in str(f) 
                          and "/Tech/" not in str(f) and "/Culture/" not in str(f)]
        
        breakdown = {
            "daily": min(50, len(daily_files)),
            "reference_tech": min(40, len(reference_tech)), 
            "reference_culture": min(30, len(reference_culture)),
            "l_directory": min(50, len(l_files)),
            "other_reference": min(30, len(other_reference))
        }
        
        selected_files = []
        
        if daily_files:
            daily_sample = daily_files[-breakdown["daily"]:]
            selected_files.extend(daily_sample)
        
        if reference_tech:
            tech_sample = reference_tech[:breakdown["reference_tech"]]
            selected_files.extend(tech_sample)
        
        if reference_culture:
            culture_sample = reference_culture[:breakdown["reference_culture"]]
            selected_files.extend(culture_sample)
        
        if l_files:
            l_sample = l_files[:breakdown["l_directory"]]
            selected_files.extend(l_sample)
        
        if other_reference:
            other_sample = other_reference[:breakdown["other_reference"]]
            selected_files.extend(other_sample)
        
        logger.info(f"Strategic subset: {len(selected_files)} files selected")
        logger.info(f"  Daily: {len([f for f in selected_files if '/Daily/' in str(f)])}")
        logger.info(f"  Reference/Tech: {len([f for f in selected_files if '/Reference/Tech/' in str(f)])}")
        logger.info(f"  Reference/Culture: {len([f for f in selected_files if '/Reference/Culture/' in str(f)])}")
        logger.info(f"  L/ directory: {len([f for f in selected_files if '/L/' in str(f)])}")
        logger.info(f"  Other Reference: {len([f for f in selected_files if '/Reference/' in str(f) and '/Tech/' not in str(f) and '/Culture/' not in str(f)])}")
        
        return selected_files