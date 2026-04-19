{ pkgs, ... }:

{
  environment.systemPackages = with pkgs; [
    nodejs_22
    playwright-driver.browsers
    playwright-mcp
    playwright-test
  ];

  environment.variables = {
    PLAYWRIGHT_BROWSERS_PATH = "${pkgs.playwright-driver.browsers}";
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = "1";
  };
}
