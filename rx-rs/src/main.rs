use rx_rs::ingestion::catalog::build_title;
fn main() {
    let source: &str = "NADAC";
    let year: u16 = 2025;

    let title = build_title(source, year);
    println!("Title: {title}");
}
