class ProjectWorkspaces < Formula
  desc "Set up local Git checkouts and shared project files across Macs"
  homepage "https://github.com/cameronehrlich/project-workspaces"
  url "https://github.com/cameronehrlich/project-workspaces/archive/36430e8c2ba28d51c5778f28604fb5b96322f727.tar.gz"
  version "0.7.0"
  sha256 "0b7c551de6bd3fec13d4b283f3a53561d2f4a254df278c208dd30650c5814eb0"
  license "MIT"

  depends_on "python@3.14"
  depends_on :macos

  def install
    # The CLI uses only the standard library. Keep the offline spec beside its source.
    libexec.install "src", "pyproject.toml", "SPEC.md"
    pkgshare.install "skills"
    (bin/"project").write <<~PYTHON
      #!#{Formula["python@3.14"].opt_bin}/python3.14 -IS
      import sys
      sys.path.insert(0, "#{libexec}/src")
      from project_workspaces.cli import main
      sys.exit(main())
    PYTHON
  end

  test do
    ENV["PROJECT_SHARED_ROOT"] = (testpath/"shared").to_s
    (testpath/"shared").mkpath
    assert_match "demo ready", shell_output("#{bin}/project init demo --no-input")
    assert_match "Registered", shell_output("#{bin}/project add demo example/sample --optional")
    assert_match "Registered", shell_output("#{bin}/project add demo gitlab.com/example/team/service --optional")
    assert_match "demo ready", shell_output("#{bin}/project doctor demo")
    assert_match "upload_unknown", shell_output("#{bin}/project recovery --all --offline --json")
    assert_match "name_size_digest", shell_output("#{bin}/project portfolio --offline --json")
    assert_match "demo inspected", shell_output("#{bin}/project storage demo")
    assert_match "nothing_selected", shell_output("#{bin}/project clean demo --json")
    assert_path_exists libexec/"src/project_workspaces/cloud.swift"
    assert_match "Retire temporary checkout links", shell_output("#{bin}/project spec")
    assert_path_exists pkgshare/"skills/project-workspaces/SKILL.md"
  end
end
