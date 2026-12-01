use crate::config::{NADAC_TITLE, SDUD_TITLE};

/// Builds catalog dataset title for source and year
///
/// # Panics
/// Panics if `source` is not "SDUD" or "NADAC"
pub fn build_title(source: &str, year: u16) -> String {
    let base = match source {
        "sdud" => SDUD_TITLE,
        "nadac" => NADAC_TITLE,
        _ => panic!("unknown source: {source}"),
    };

    format!("{base} {year}")
}
