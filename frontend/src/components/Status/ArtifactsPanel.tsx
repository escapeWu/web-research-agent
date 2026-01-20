import { useAgentStore, Artifact } from '../../stores/agentStore';
import { Download, FileText, Image, Database, FileSearch, Package, ExternalLink } from 'lucide-react';

const API_BASE = import.meta.env.DEV ? 'http://localhost:8000' : '';

// Icons for different file types
const FILE_TYPE_ICONS: Record<string, React.ReactNode> = {
  'report': <FileText size={18} className="text-green-400" />,
  'chart': <Image size={18} className="text-purple-400" />,
  'data': <Database size={18} className="text-blue-400" />,
  'research_note': <FileSearch size={18} className="text-amber-400" />,
};

// Colors for different file types
const FILE_TYPE_COLORS: Record<string, string> = {
  'report': 'bg-green-500/10 border-green-500/30 hover:bg-green-500/20',
  'chart': 'bg-purple-500/10 border-purple-500/30 hover:bg-purple-500/20',
  'data': 'bg-blue-500/10 border-blue-500/30 hover:bg-blue-500/20',
  'research_note': 'bg-amber-500/10 border-amber-500/30 hover:bg-amber-500/20',
};

// Human readable file type labels
const FILE_TYPE_LABELS: Record<string, string> = {
  'report': 'Report',
  'chart': 'Chart',
  'data': 'Data',
  'research_note': 'Research Note',
};

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
  });
}

interface ArtifactCardProps {
  artifact: Artifact;
  isPrimary?: boolean;
}

function ArtifactCard({ artifact, isPrimary = false }: ArtifactCardProps) {
  const icon = FILE_TYPE_ICONS[artifact.file_type] || <Package size={18} />;
  const colorClass = FILE_TYPE_COLORS[artifact.file_type] || 'bg-dark-surface border-dark-border';
  const label = FILE_TYPE_LABELS[artifact.file_type] || artifact.file_type;

  const downloadUrl = `${API_BASE}${artifact.download_url}`;

  const handleDownload = () => {
    window.open(downloadUrl, '_blank');
  };

  const handlePreview = () => {
    // For images and text files, open preview
    const previewUrl = downloadUrl.replace('/download/', '/preview/');
    window.open(previewUrl, '_blank');
  };

  const canPreview = artifact.mime_type.startsWith('image/') ||
                     artifact.mime_type.startsWith('text/') ||
                     artifact.mime_type === 'application/pdf';

  return (
    <div
      className={`p-3 rounded-lg border transition-colors ${colorClass} ${
        isPrimary ? 'ring-2 ring-primary-500/50' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0 flex-1">
          {icon}
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium text-dark-text truncate" title={artifact.filename}>
              {artifact.filename}
            </p>
            <p className="text-xs text-dark-muted">
              {label} • {formatFileSize(artifact.size_bytes)} • {formatDate(artifact.created_at)}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          {canPreview && (
            <button
              onClick={handlePreview}
              className="p-1.5 rounded hover:bg-white/10 text-dark-muted hover:text-dark-text transition-colors"
              title="Preview"
            >
              <ExternalLink size={14} />
            </button>
          )}
          <button
            onClick={handleDownload}
            className="p-1.5 rounded hover:bg-white/10 text-dark-muted hover:text-dark-text transition-colors"
            title="Download"
          >
            <Download size={14} />
          </button>
        </div>
      </div>
      {isPrimary && (
        <div className="mt-2 pt-2 border-t border-white/10">
          <span className="text-xs text-primary-400 font-medium">📄 Primary Report</span>
        </div>
      )}
    </div>
  );
}

export function ArtifactsPanel() {
  const { artifactsData, status } = useAgentStore();

  // Don't show if no artifacts or still processing
  if (!artifactsData || artifactsData.total_count === 0) {
    return null;
  }

  // Group artifacts by type
  const groupedArtifacts = artifactsData.artifacts.reduce((acc, artifact) => {
    const type = artifact.file_type;
    if (!acc[type]) acc[type] = [];
    acc[type].push(artifact);
    return acc;
  }, {} as Record<string, Artifact[]>);

  const primaryReport = artifactsData.primary_report;

  return (
    <div className="border-t border-dark-border bg-dark-bg/80 p-4 animate-fade-in">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Package size={18} className="text-primary-400" />
          <h3 className="text-sm font-semibold text-dark-text">Research Artifacts</h3>
        </div>
        <span className="text-xs text-dark-muted">
          {artifactsData.total_count} file{artifactsData.total_count !== 1 ? 's' : ''} ready
        </span>
      </div>

      {/* Primary report highlighted */}
      {primaryReport && (
        <div className="mb-3">
          <ArtifactCard artifact={primaryReport} isPrimary />
        </div>
      )}

      {/* Other artifacts by category */}
      <div className="space-y-3">
        {Object.entries(groupedArtifacts).map(([type, artifacts]) => {
          // Skip primary report in the list
          const filteredArtifacts = primaryReport
            ? artifacts.filter(a => a.filename !== primaryReport.filename)
            : artifacts;

          if (filteredArtifacts.length === 0) return null;

          return (
            <div key={type}>
              <p className="text-xs text-dark-muted mb-1.5 uppercase tracking-wide">
                {FILE_TYPE_LABELS[type] || type}s ({filteredArtifacts.length})
              </p>
              <div className="space-y-1.5">
                {filteredArtifacts.map((artifact) => (
                  <ArtifactCard key={artifact.file_path} artifact={artifact} />
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Download all button */}
      {artifactsData.total_count > 1 && (
        <div className="mt-4 pt-3 border-t border-dark-border">
          <a
            href={`${API_BASE}/api/files/list`}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-primary-400 hover:text-primary-300 flex items-center gap-1"
          >
            <ExternalLink size={12} />
            View all files in browser
          </a>
        </div>
      )}
    </div>
  );
}
