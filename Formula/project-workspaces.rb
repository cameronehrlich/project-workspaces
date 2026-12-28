class ProjectWorkspaces < Formula
  desc "Set up local Git checkouts and shared project files across Macs"
  homepage "https://github.com/cameronehrlich/project-workspaces"
  url "https://github.com/cameronehrlich/project-workspaces/archive/2345a5f63650ade98e6bf2622bbb654eb1edb970.tar.gz"
  version "0.6.1"
  sha256 "b92dcb54855a5f9279044cd2aa19f88b4b9bbb6bab6b5721d68f3ddb5a302ac7"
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
    assert_match "demo inspected", shell_output("#{bin}/project storage demo")
    assert_match "nothing_selected", shell_output("#{bin}/project clean demo --json")
    assert_path_exists libexec/"src/project_workspaces/cloud.swift"
    assert_match "Retire temporary checkout links", shell_output("#{bin}/project spec")
    assert_path_exists pkgshare/"skills/project-workspaces/SKILL.md"
  end
end
