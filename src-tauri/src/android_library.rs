//! Pure helpers shared by the Android document bridge and its desktop-runnable tests.
//!
//! Android picker callbacks are untrusted input at this boundary: paths are
//! canonicalized again, sizes are checked before reading, and transfers are
//! strictly validated here rather than in the webview.

use std::fs;
use std::path::{Path, PathBuf};

pub const MAX_IMPORT_BYTES: u64 = 16 * 1024 * 1024;
pub const MAX_ANDROID_EXPORT_BYTES: usize = 32 * 1024 * 1024;
/// Longest valid padded base64 representation of a 32 MiB payload.
pub const MAX_EXPORT_BASE64_CHARS: usize = ((MAX_ANDROID_EXPORT_BYTES + 2) / 3) * 4;
pub const ALLOWED_EXPORT_MIME_TYPES: &[&str] = &[
    "text/markdown",
    "text/plain",
    "text/html",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
];

/// The display name (not the randomized staging name) controls the extension.
pub fn is_supported_markdown_name(name: &str) -> bool {
    let Some(extension) = Path::new(name).extension().and_then(|value| value.to_str()) else {
        return false;
    };
    let extension = extension.to_ascii_lowercase();
    crate::MARKDOWN_EXTENSIONS.contains(&extension.as_str())
}

pub fn import_size_within_limit(bytes: u64) -> bool {
    bytes <= MAX_IMPORT_BYTES
}

pub fn is_allowed_export_mime(mime_type: &str) -> bool {
    ALLOWED_EXPORT_MIME_TYPES.contains(&mime_type)
}

pub fn encoded_export_within_limit(encoded_len: usize) -> bool {
    encoded_len <= MAX_EXPORT_BASE64_CHARS
}

fn base64_value(byte: u8) -> Option<u8> {
    match byte {
        b'A'..=b'Z' => Some(byte - b'A'),
        b'a'..=b'z' => Some(byte - b'a' + 26),
        b'0'..=b'9' => Some(byte - b'0' + 52),
        b'+' => Some(62),
        b'/' => Some(63),
        _ => None,
    }
}

/// Decode canonical, padded RFC 4648 standard base64.
///
/// Whitespace, URL-safe alphabet characters, misplaced padding and non-zero
/// unused padding bits are rejected instead of being silently ignored.
pub fn decode_base64_strict(input: &str) -> Result<Vec<u8>, String> {
    let bytes = input.as_bytes();
    if bytes.is_empty() {
        return Ok(Vec::new());
    }
    if bytes.len() % 4 != 0 {
        return Err("Base64 长度无效：必须为 4 的倍数并包含标准填充。".into());
    }
    let mut output = Vec::with_capacity((bytes.len() / 4) * 3);
    let total_quads = bytes.len() / 4;
    for (index, chunk) in bytes.chunks_exact(4).enumerate() {
        let is_last = index + 1 == total_quads;
        let second_is_padding = chunk[2] == b'=';
        let third_is_padding = chunk[3] == b'=';
        if (second_is_padding || third_is_padding) && !is_last {
            return Err("Base64 填充只能出现在末尾。".into());
        }
        if second_is_padding && !third_is_padding {
            return Err("Base64 填充数量或位置无效。".into());
        }
        let Some(first) = base64_value(chunk[0]) else {
            return Err("Base64 包含无效字符。".into());
        };
        let Some(second) = base64_value(chunk[1]) else {
            return Err("Base64 包含无效字符。".into());
        };
        if second_is_padding {
            // With two padding characters only the high four bits of the
            // second symbol carry payload; the other bits must be zero.
            if second & 0x0f != 0 {
                return Err("Base64 的填充位无效。".into());
            }
            output.push((first << 2) | (second >> 4));
            continue;
        }
        let Some(third) = base64_value(chunk[2]) else {
            return Err("Base64 包含无效字符。".into());
        };
        if third_is_padding {
            // With one padding character the low two bits of the third
            // symbol are unused and must be zero.
            if third & 0x03 != 0 {
                return Err("Base64 的填充位无效。".into());
            }
            output.push((first << 2) | (second >> 4));
            output.push((second << 4) | (third >> 2));
            continue;
        }
        let Some(fourth) = base64_value(chunk[3]) else {
            return Err("Base64 包含无效字符。".into());
        };
        output.push((first << 2) | (second >> 4));
        output.push((second << 4) | (third >> 2));
        output.push((third << 6) | fourth);
    }
    Ok(output)
}

/// Decode export content with a bounded allocation, both before and after decode.
pub fn decode_export_base64(input: &str) -> Result<Vec<u8>, String> {
    if !encoded_export_within_limit(input.len()) {
        return Err("导出内容超过 32 MiB 上限。".into());
    }
    let decoded = decode_base64_strict(input)?;
    if decoded.len() > MAX_ANDROID_EXPORT_BYTES {
        return Err("导出内容超过 32 MiB 上限。".into());
    }
    Ok(decoded)
}

/// Strict UTF-8 decode that removes one leading UTF-8 BOM, if present.
pub fn decode_utf8_strip_bom(bytes: &[u8]) -> Result<String, String> {
    let payload = if bytes.starts_with(&[0xEF, 0xBB, 0xBF]) {
        &bytes[3..]
    } else {
        bytes
    };
    std::str::from_utf8(payload)
        .map(str::to_owned)
        .map_err(|error| format!("不是有效的 UTF-8 文本（位于字节 {}）", error.valid_up_to()))
}

/// Pick the first free child name: "note.md", "note (2).md", "note (3).md".
///
/// The extension is preserved and only the final extension is treated as such,
/// so "notes.2026.md" becomes "notes.2026 (2).md".
pub fn unique_candidate_name<F>(name: &str, mut exists: F) -> String
where
    F: FnMut(&str) -> bool,
{
    if !exists(name) {
        return name.to_string();
    }
    let (stem, extension) = match name.rsplit_once('.') {
        Some((stem, extension)) if !stem.is_empty() && !extension.is_empty() => (stem, Some(extension)),
        _ => (name, None),
    };
    for index in 2u64..=u64::MAX {
        let candidate = match extension {
            Some(extension) => format!("{stem} ({index}).{extension}"),
            None => format!("{stem} ({index})"),
        };
        if !exists(&candidate) {
            return candidate;
        }
    }
    unreachable!("the candidate namespace is finite")
}

/// Re-canonicalize a picker result and require a regular file below import_dir.
/// Returns the canonical path that is safe to read and later remove.
pub fn validate_staged_file(candidate: &str, import_dir: &Path) -> Result<PathBuf, String> {
    let canonical_dir = fs::canonicalize(import_dir)
        .map_err(|error| format!("无法确认导入暂存目录: {error}"))?;
    let canonical_file = fs::canonicalize(candidate)
        .map_err(|error| format!("无法确认导入暂存文件: {error}"))?;
    if !canonical_file.starts_with(&canonical_dir) {
        return Err("导入暂存文件超出了应用缓存目录。".into());
    }
    let metadata = fs::metadata(&canonical_file)
        .map_err(|error| format!("无法读取导入暂存文件信息: {error}"))?;
    if !metadata.is_file() {
        return Err("导入暂存路径不是普通文件。".into());
    }
    Ok(canonical_file)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    #[test]
    fn base64_decodes_standard_utf8_and_all_padding_forms() {
        assert_eq!(decode_base64_strict("").unwrap(), b"");
        assert_eq!(decode_base64_strict("Zg==").unwrap(), b"f");
        assert_eq!(decode_base64_strict("Zm8=").unwrap(), b"fo");
        assert_eq!(decode_base64_strict("Zm9v").unwrap(), b"foo");
        let decoded = decode_base64_strict("SGVsbG8sIElua3N0b25lISDkuK3mloc=").unwrap();
        assert_eq!(String::from_utf8(decoded).unwrap(), "Hello, Inkstone! 中文");
    }

    #[test]
    fn base64_rejects_invalid_alphabet_length_and_padding() {
        for invalid in [
            "Zm9v!", "Zm9", "Zg", "====", "Zg===", "Z=== ", " Zm9v", "Zm9v\n", "Zh==", "Zm9=",
            "Zm=v", "Zg==Zg==", "Zg=v", "////=", "中文",
        ] {
            assert!(decode_base64_strict(invalid).is_err(), "must reject {invalid:?}");
        }
    }

    #[test]
    fn utf8_decoding_strips_one_bom_and_rejects_invalid_bytes() {
        assert_eq!(decode_utf8_strip_bom(b"note").unwrap(), "note");
        assert_eq!(decode_utf8_strip_bom(b"\xEF\xBB\xBFnote").unwrap(), "note");
        assert_eq!(decode_utf8_strip_bom(b"\xEF\xBB\xBF").unwrap(), "");
        assert_eq!(decode_utf8_strip_bom(b"\xEF\xBB\xBF\xEF\xBB\xBFnote").unwrap(), "\u{feff}note");
        assert!(decode_utf8_strip_bom(&[0xFF, 0xFE]).is_err());
        assert!(decode_utf8_strip_bom(&[0xEF, 0xBB, 0xBF, 0xC3, 0x28]).is_err());
    }

    #[test]
    fn collision_candidates_increment_without_touching_other_dots() {
        let occupied: HashSet<String> = ["note.md", "note (2).md"]
            .into_iter().map(str::to_owned).collect();
        assert_eq!(unique_candidate_name("note.md", |name| occupied.contains(name)), "note (3).md");
        assert_eq!(unique_candidate_name("fresh.md", |name| occupied.contains(name)), "fresh.md");
        let dotted: HashSet<String> = ["notes.2026.md", "notes.2026 (2).md"]
            .into_iter().map(str::to_owned).collect();
        assert_eq!(unique_candidate_name("notes.2026.md", |name| dotted.contains(name)), "notes.2026 (3).md");
        assert_eq!(unique_candidate_name("README", |_| false), "README");
    }

    #[test]
    fn extension_whitelist_is_case_insensitive_and_closed() {
        for valid in ["a.md", "a.MARKDOWN", "a.mdown", "a.mkd", "a.TXT", "notes.backup.md"] {
            assert!(is_supported_markdown_name(valid), "should accept {valid}");
        }
        for invalid in ["a.docx", "a.pdf", "a", "a.", ".md", "md", "a.md.exe", "a.txt "] {
            assert!(!is_supported_markdown_name(invalid), "should reject {invalid}");
        }
    }

    #[test]
    fn size_limits_are_inclusive_at_exactly_sixteen_and_thirty_two_mib() {
        assert!(import_size_within_limit(MAX_IMPORT_BYTES));
        assert!(!import_size_within_limit(MAX_IMPORT_BYTES + 1));
        assert!(import_size_within_limit(0));
        assert!(encoded_export_within_limit(MAX_EXPORT_BASE64_CHARS));
        assert!(!encoded_export_within_limit(MAX_EXPORT_BASE64_CHARS + 1));
        assert_eq!(MAX_IMPORT_BYTES, 16 * 1024 * 1024);
        assert_eq!(MAX_ANDROID_EXPORT_BYTES, 32 * 1024 * 1024);
        let decoded = decode_export_base64("SGVsbG8=").unwrap();
        assert_eq!(decoded, b"Hello");
    }

    #[test]
    fn mime_whitelist_matches_the_frozen_contract_exactly() {
        for allowed in [
            "text/markdown",
            "text/plain",
            "text/html",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ] {
            assert!(is_allowed_export_mime(allowed));
        }
        for rejected in ["", "text/csv", "application/pdf", "TEXT/PLAIN", "text/plain; charset=utf-8", "text/plain "] {
            assert!(!is_allowed_export_mime(rejected), "should reject {rejected:?}");
        }
    }

    #[test]
    fn staging_validation_accepts_only_files_inside_import_cache() {
        let temp = tempfile::tempdir().unwrap();
        let imports = temp.path().join("inkstone-imports");
        let other = temp.path().join("inkstone-imports-evil");
        fs::create_dir_all(&imports).unwrap();
        fs::create_dir_all(&other).unwrap();
        let staged = imports.join("id.md");
        let outside = other.join("other.md");
        fs::write(&staged, b"ok").unwrap();
        fs::write(&outside, b"no").unwrap();

        let validated = validate_staged_file(staged.to_str().unwrap(), &imports).unwrap();
        assert_eq!(validated, fs::canonicalize(&staged).unwrap());
        assert!(validate_staged_file(outside.to_str().unwrap(), &imports).is_err());
        assert!(validate_staged_file(imports.to_str().unwrap(), &imports).is_err());
        assert!(validate_staged_file(imports.join("missing.md").to_str().unwrap(), &imports).is_err());
    }
}
