#!/usr/bin/env ruby
# frozen_string_literal: true

# Which files the two repository checks look at. Run: ruby tests/test_repo_scripts.rb
# Every case runs the real script in a temporary copy, with an invented term.

require "fileutils"
require "minitest/autorun"
require "open3"
require "tmpdir"

class RepoScriptsTest < Minitest::Test
  ROOT = File.expand_path("..", __dir__)
  TERM = "Zzyzxfamily"
  # A Git hook sets GIT_DIR. It must not leak into the temporary repositories.
  GIT_ENV = ENV.keys.grep(/\AGIT_/).to_h { |key| [key, nil] }.freeze

  def git(dir, *args)
    out, status = Open3.capture2e(GIT_ENV, "git", "-C", dir, "-c", "user.name=t", "-c", "user.email=t@example.com",
                                  "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args)
    assert status.success?, "git #{args.join(' ')}: #{out}"
    out.strip
  end

  def write(dir, path, text)
    full = File.join(dir, path)
    FileUtils.mkdir_p(File.dirname(full))
    File.write(full, text, mode: "a")
  end

  # --- privacy-audit-repo -------------------------------------------------

  # A repository whose term was added and removed on a side line of history.
  # The block decides which ref keeps that line reachable.
  def audit_passes?
    Dir.mktmpdir do |dir|
      FileUtils.mkdir_p(File.join(dir, "scripts"))
      FileUtils.cp(File.join(ROOT, "scripts/privacy-audit-repo"), File.join(dir, "scripts"))
      write(dir, ".private/anonymization-denylist.txt", "#{TERM}\n")
      write(dir, ".gitignore", ".private/\n")
      git(dir, "init", "-q", "-b", "main")
      git(dir, "add", ".")
      git(dir, "commit", "-qm", "start")
      git(dir, "checkout", "-q", "-b", "side")
      File.write(File.join(dir, "note.txt"), "#{TERM}\n")
      git(dir, "add", ".")
      git(dir, "commit", "-qm", "add")
      File.write(File.join(dir, "note.txt"), "clean\n")
      git(dir, "commit", "-qam", "remove")
      side = git(dir, "rev-parse", "side")
      git(dir, "checkout", "-q", "main")
      git(dir, "branch", "-qD", "side")
      yield dir, side
      env = GIT_ENV.merge("PRIVACY_AUDIT_REPORT_DIR" => File.join(dir, ".private/reports"))
      _, status = Open3.capture2e(env, "ruby", File.join(dir, "scripts/privacy-audit-repo"))
      status.success?
    end
  end

  def test_audit_skips_fetched_upstream_branches
    assert(audit_passes? { |dir, side| git(dir, "update-ref", "refs/remotes/upstream/main", side) })
  end

  def test_audit_scans_every_other_ref
    refs = %w[refs/heads/work refs/tags/v1 refs/remotes/origin/main refs/remotes/upstream-copy/main]
    refs.each do |ref|
      refute(audit_passes? { |dir, side| git(dir, "update-ref", ref, side) }, ref)
    end
  end

  def test_audit_scans_upstream_commits_once_merged
    refute(audit_passes? do |dir, side|
      git(dir, "update-ref", "refs/remotes/upstream/main", side)
      git(dir, "merge", "-q", "--no-edit", side)
    end)
  end

  # --- validate-repo ------------------------------------------------------

  def validate(with_git: true)
    Dir.mktmpdir do |dir|
      files, = Open3.capture2(GIT_ENV, "git", "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
      files.force_encoding("UTF-8").split("\0").each do |path|
        next unless File.file?(File.join(ROOT, path))

        FileUtils.mkdir_p(File.dirname(File.join(dir, path)))
        FileUtils.cp(File.join(ROOT, path), File.join(dir, path))
      end
      if with_git
        git(dir, "init", "-q")
        git(dir, "add", ".")
      end
      yield dir if block_given?
      Open3.capture2e(GIT_ENV, "ruby", File.join(dir, "scripts/validate-repo")).first
    end
  end

  def test_validator_passes_on_the_repository
    assert_includes validate, "validate-repo: ok"
  end

  def test_validator_ignores_a_private_folder
    out = validate { |dir| write(dir, "Genealogy/Research_Log.md", "See [old note](gone.md).\n") }
    assert_includes out, "validate-repo: ok"
  end

  def test_validator_reports_a_link_to_an_ignored_file
    out = validate do |dir|
      write(dir, "Genealogy/Private.md", "private\n")
      write(dir, "reference/glossary.md", "\n[note](../Genealogy/Private.md)\n")
    end
    assert_includes out, "reference/glossary.md: broken markdown link ../Genealogy/Private.md"
  end

  def test_validator_still_checks_a_new_file_before_it_is_added
    out = validate { |dir| write(dir, "reference/new.md", "[x](gone.md)\n") }
    assert_includes out, "reference/new.md: broken markdown link gone.md"
  end

  def test_validator_works_without_git
    assert_includes validate(with_git: false), "validate-repo: ok"
  end
end
