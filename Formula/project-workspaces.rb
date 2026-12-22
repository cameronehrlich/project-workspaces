class ProjectWorkspaces < Formula
  desc "Set up local Git checkouts and shared project files across Macs"
  homepage "https://github.com/cameronehrlich/project-workspaces"
  url "https://github.com/cameronehrlich/project-workspaces/archive/11f63ff4988dc061dd19bf42cfca27e847cad0a9.tar.gz"
  version "0.3.0"
  sha256 "6ded7b19ea4f677ca07a617d5e7487bf67782c2323acb5f39480e004ed10e3f9"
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
    assert_match "demo ready", shell_output("#{bin}/project doctor demo")
    assert_match "Migration evidence", shell_output("#{bin}/project spec")
    assert_path_exists pkgshare/"skills/project-workspaces/SKILL.md"
  end
end
